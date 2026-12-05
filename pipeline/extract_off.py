"""Extraction 3/5 et 4/5 — Open Food Facts (licence ODbL).

Deux modes d'accès à la même source :

* `bigdata` (système big data, C1 + C2) : DuckDB interroge en SQL l'export Parquet complet
  (~4,8 M produits) hébergé sur Hugging Face, sans le télécharger, et garde les produits
  français les plus scannés. Sortie : data/raw/off_france.parquet
* `api` (service web REST, C1) : interroge l'API v2 produit par produit pour une liste de
  codes-barres (data/raw/barcodes.txt, un code par ligne). Sortie : data/raw/off_api.json
  Le même client sert à l'application pour un code-barres inconnu de la base.

Lancement : python -m pipeline.extract_off bigdata --limit 30000
            python -m pipeline.extract_off api
"""
import argparse
import json
import sys
import time

import duckdb
import httpx

from pipeline.common import RAW, ROOT, USER_AGENT, get_logger

log = get_logger("extract_off")

PARQUET_URL = "https://huggingface.co/datasets/openfoodfacts/product-database/resolve/main/food.parquet"
API_URL = "https://world.openfoodfacts.org/api/v2/product/{code}.json"
API_FIELDS = "code,product_name,product_name_fr,brands,nutriscore_grade,nutriments"
NUTRIMENTS = {"energy-kcal_100g": "kcal", "proteins_100g": "protein_g", "carbohydrates_100g": "carbs_g",
              "fat_100g": "fat_g", "sugars_100g": "sugars_g", "fiber_100g": "fiber_g",
              "saturated-fat_100g": "sat_fat_g", "salt_100g": "salt_g"}


def resolve_cdn_url(url: str) -> str:
    """Résout une fois la redirection Hugging Face vers l'URL signée du CDN.

    Incident du 05/12/2026 (docs/incidents/2026-12-05-hf-429.md) : DuckDB lit le Parquet par
    milliers de requêtes « Range » ; passées par huggingface.co, elles épuisaient le quota du
    résolveur (3 000 requêtes / 5 min) et l'IP recevait des 429. Le CDN n'a pas ce plafond.
    """
    response = httpx.head(url, headers={"User-Agent": USER_AGENT}, follow_redirects=False, timeout=30)
    if response.status_code in (301, 302, 307, 308):
        return response.headers["location"]
    response.raise_for_status()
    return url


def extract_bigdata(limit: int, source: str = PARQUET_URL) -> int:
    query = (ROOT / "pipeline" / "sql" / "off_france_top.sql").read_text(encoding="utf-8")
    con = duckdb.connect()
    try:
        if source.startswith("http"):
            # L'URL signée du CDN contient « filename*= » : DuckDB doit accepter l'astérisque littéral.
            con.execute("INSTALL httpfs; LOAD httpfs; SET allow_asterisks_in_http_paths = true;")
            source = resolve_cdn_url(source)
        frame = con.execute(query, {"source": source, "limit": limit}).df()
    finally:
        con.close()
    output = RAW / "off_france.parquet"
    frame.to_parquet(output, index=False)
    log.info("%d produits écrits dans %s", len(frame), output)
    return len(frame)


def fetch_product(code: str, client: httpx.Client) -> dict | None:
    """Retourne la fiche normalisée d'un produit, ou None s'il est inconnu d'Open Food Facts."""
    if not code.isdigit() or not 8 <= len(code) <= 14:
        raise ValueError(f"code-barres invalide : {code!r}")
    response = client.get(API_URL.format(code=code), params={"fields": API_FIELDS})
    if response.status_code == 404:
        return None
    response.raise_for_status()
    payload = response.json()
    if payload.get("status") != 1:
        return None
    product = payload["product"]
    nutriments = product.get("nutriments", {})
    return {
        "code": code,
        "name": product.get("product_name_fr") or product.get("product_name"),
        "brands": product.get("brands"),
        "nutriscore_grade": product.get("nutriscore_grade"),
        **{name: nutriments.get(key) for key, name in NUTRIMENTS.items()},
    }


def extract_api(barcodes: list[str], pause: float = 0.7) -> list[dict]:
    # L'API limite les lectures produit à 100 requêtes/minute : une pause de 0,7 s reste en dessous.
    products = []
    with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=20) as client:
        for code in barcodes:
            try:
                product = fetch_product(code, client)
            except (httpx.HTTPError, ValueError) as exc:
                log.warning("produit %s ignoré : %s", code, exc)
                continue
            if product:
                products.append(product)
            time.sleep(pause)
    output = RAW / "off_api.json"
    output.write_text(json.dumps(products, ensure_ascii=False, indent=1), encoding="utf-8")
    log.info("%d produits sur %d récupérés dans %s", len(products), len(barcodes), output)
    return products


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mode", choices=["bigdata", "api"])
    parser.add_argument("--limit", type=int, default=30000)
    args = parser.parse_args()
    try:
        if args.mode == "bigdata":
            extract_bigdata(args.limit)
        else:
            path = RAW / "barcodes.txt"
            codes = [line.strip() for line in path.read_text().splitlines() if line.strip()]
            extract_api(codes)
    except Exception as exc:
        log.error("extraction Open Food Facts (%s) échouée : %s", args.mode, exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
