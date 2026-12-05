"""Client de l'API REST Open Food Facts, partagé par le pipeline et l'application.

Sécurité (OWASP API7 / API10) : le code-barres est validé (8 à 14 chiffres) avant tout appel, l'hôte est
fixe (pas d'URL fournie par l'utilisateur), la réponse est validée et réduite aux champs attendus.
"""
import httpx

API_URL = "https://world.openfoodfacts.org/api/v2/product/{code}.json"
API_FIELDS = "code,product_name,product_name_fr,brands,nutriscore_grade,nutriments"
NUTRIMENTS = {"energy-kcal_100g": "kcal", "proteins_100g": "protein_g", "carbohydrates_100g": "carbs_g",
              "fat_100g": "fat_g", "sugars_100g": "sugars_g", "fiber_100g": "fiber_g",
              "saturated-fat_100g": "sat_fat_g", "salt_100g": "salt_g"}


def valid_barcode(code: str) -> bool:
    return code.isdigit() and 8 <= len(code) <= 14


def _number(value):
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def fetch_product(code: str, client: httpx.Client) -> dict | None:
    """Retourne la fiche normalisée d'un produit, ou None s'il est inconnu d'Open Food Facts."""
    if not valid_barcode(code):
        raise ValueError(f"code-barres invalide : {code!r}")
    response = client.get(API_URL.format(code=code), params={"fields": API_FIELDS})
    if response.status_code == 404:
        return None
    response.raise_for_status()
    payload = response.json()
    if payload.get("status") != 1:
        return None
    product = payload.get("product") or {}
    nutriments = product.get("nutriments") or {}
    return {
        "code": code,
        "name": (product.get("product_name_fr") or product.get("product_name") or "").strip() or None,
        "brands": product.get("brands"),
        "nutriscore_grade": product.get("nutriscore_grade"),
        **{name: _number(nutriments.get(key)) for key, name in NUTRIMENTS.items()},
    }
