"""Extraction 5/5 — scraping web (C1) : recommandations nutritionnelles officielles.

Source : Santé publique France, « Recommandations relatives à l'alimentation, à l'activité
physique et à la sédentarité pour les adultes » (socle du PNNS 4). Ces passages alimentent
la base de connaissances du chatbot, qui doit citer sa source à chaque réponse.

1. Scraping de la page HTML du document : titre, résumé, auteurs, lien du PDF.
2. Téléchargement du PDF et extraction du texte page par page.
3. Découpage en passages (~900 caractères) rattachés à leur titre de section.

robots.txt du site vérifié le 05/12/2026 : pages documents et /sites/default/files autorisés.
Une seule requête par ressource, résultat mis en cache dans data/raw.
Sortie : data/raw/guidelines_raw.json

Lancement : python -m pipeline.scrape_guidelines
"""
import json
import re
import sys
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup
from pypdf import PdfReader

from pipeline.common import RAW, USER_AGENT, download, get_logger

log = get_logger("scrape_guidelines")

PAGE_URL = ("https://www.santepubliquefrance.fr/determinants-de-sante/nutrition-et-activite-physique/"
            "documents/rapport-synthese/recommandations-relatives-a-l-alimentation-a-l-activite-physique-"
            "et-a-la-sedentarite-pour-les-adultes")
OUTPUT = RAW / "guidelines_raw.json"
# Titres numérotés du document (« 4.2 Les fruits et légumes ») : servent à rattacher chaque passage.
HEADING = re.compile(r"^\s*(\d+(?:\.\d+){0,2})\.?\s+([A-ZÀ-Ý][^.\n]{3,90})$")
# En-tête répété en haut de chaque page du PDF.
RUNNING_HEADER = re.compile(r"Santé publique France\s*/\s*Recommandations.*?/\s*p\.\s*\d+", re.S)


def scrape_page(html: str) -> dict:
    soup = BeautifulSoup(html, "html.parser")
    main = soup.find("main") or soup
    title = main.find("h1").get_text(" ", strip=True)
    summary = next((p.get_text(" ", strip=True) for p in main.find_all("p")
                    if len(p.get_text(strip=True)) > 200), "")
    pdf = next(a["href"] for a in main.find_all("a", href=True)
               if a["href"].endswith(".pdf") and "-eng" not in a["href"])
    return {"title": title, "summary": summary, "pdf_url": urljoin(PAGE_URL, pdf)}


def split_passages(pages: list[str], max_chars: int = 900) -> list[dict]:
    passages, section, buffer, start_page = [], "Introduction", "", 1

    def flush(page_no: int):
        nonlocal buffer
        text = re.sub(r"\s+", " ", buffer).strip()
        if text:
            passages.append({"section": section, "page": start_page, "text": text})
        buffer = ""

    for page_no, page in enumerate(pages, start=1):
        for line in RUNNING_HEADER.sub("", page).splitlines():
            match = HEADING.match(line)
            if match and "...." not in line:  # les lignes du sommaire ont des pointillés
                flush(page_no)
                section, start_page = f"{match[1]} {match[2].strip()}", page_no
                continue
            if not buffer:
                start_page = page_no
            buffer += line + "\n"
            if len(buffer) >= max_chars and line.rstrip().endswith((".", ";", ":")):
                flush(page_no)
    flush(len(pages))
    return passages


def main() -> int:
    try:
        response = httpx.get(PAGE_URL, headers={"User-Agent": USER_AGENT}, timeout=30, follow_redirects=True)
        response.raise_for_status()
        meta = scrape_page(response.text)
        pdf_path = download(meta["pdf_url"], RAW / "spf_recommandations_adultes.pdf")
        pages = [page.extract_text() or "" for page in PdfReader(pdf_path).pages]
    except Exception as exc:
        log.error("scraping des recommandations échoué : %s", exc)
        return 1
    passages = split_passages(pages)
    for passage in passages:
        passage.update(source="Santé publique France", title=meta["title"], url=meta["pdf_url"])
    OUTPUT.write_text(json.dumps({"page": PAGE_URL, **meta, "passages": passages},
                                 ensure_ascii=False, indent=1), encoding="utf-8")
    log.info("%d passages extraits de %d pages dans %s", len(passages), len(pages), OUTPUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
