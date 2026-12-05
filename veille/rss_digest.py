"""Agrégateur de veille (C6) : lit les flux RSS/Atom de veille/feeds.csv et produit une synthèse hebdomadaire.

Outil gratuit et sans compte (budget 0 €), complément d'un lecteur RSS. Le script :
1. récupère chaque flux (RSS 2.0 ou Atom), en tolérant qu'un flux soit indisponible ;
2. garde les articles des N derniers jours qui touchent un mot-clé des thématiques suivies ;
3. écrit un fichier Markdown accessible (titres hiérarchisés, liens explicites, aucun tableau complexe)
   dans docs/veille/digests/AAAA-Sxx.md, prêt à être relu, annoté puis diffusé.

Lancement : python veille/rss_digest.py [--jours 7]
"""
import argparse
import csv
import html
import re
import sys
import xml.etree.ElementTree as ET
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
FEEDS = Path(__file__).with_name("feeds.csv")
OUT_DIR = ROOT / "docs" / "veille" / "digests"
ATOM = "{http://www.w3.org/2005/Atom}"
KEYWORDS = {
    "reglementaire": ["ai act", "intelligence artificielle", "santé", "health", "rgpd", "gdpr", "données personnelles",
                      "transparence", "transparency", "high-risk", "haut risque", "general-purpose", "code of practice"],
    "securite": ["prompt injection", "llm", "agent", "top 10", "excessive agency", "rag"],
    "technique": ["tool calling", "function calling", "agent", "rag", "retrieval", "mistral", "evaluation",
                  "fastapi", "scikit", "small model", "quantiz"],
}


def _date(text: str | None) -> datetime | None:
    if not text:
        return None
    try:
        parsed = parsedate_to_datetime(text)
    except (TypeError, ValueError):
        try:
            parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def parse_feed(xml: str) -> list[dict]:
    """Articles d'un flux RSS 2.0 ou Atom : titre, lien, date, résumé (texte brut, 300 caractères)."""
    root = ET.fromstring(xml)  # noqa: S314 (flux de sources listées et relues, pas d'entrée utilisateur)
    items = []
    for item in root.iter("item"):
        items.append({"titre": (item.findtext("title") or "").strip(), "lien": (item.findtext("link") or "").strip(),
                      "date": _date(item.findtext("pubDate")), "resume": item.findtext("description") or ""})
    for entry in root.iter(f"{ATOM}entry"):
        link = entry.find(f"{ATOM}link")
        items.append({"titre": (entry.findtext(f"{ATOM}title") or "").strip(),
                      "lien": link.get("href", "") if link is not None else "",
                      "date": _date(entry.findtext(f"{ATOM}updated") or entry.findtext(f"{ATOM}published")),
                      "resume": entry.findtext(f"{ATOM}summary") or entry.findtext(f"{ATOM}content") or ""})
    for item in items:
        text = html.unescape(html.unescape(re.sub(r"<[^>]+>", " ", item["resume"])))  # flux doublement échappés
        item["resume"] = re.sub(r"\s+", " ", text).strip()[:300]
        item["titre"] = html.unescape(item["titre"])
    return items


def relevant(item: dict, feed: dict) -> bool:
    if feed["url"].endswith("releases.atom"):  # versions de nos dépendances : toutes utiles
        return True
    text = f"{item['titre']} {item['resume']}".lower()
    theme = feed["theme"]
    return any(keyword in text for keyword in KEYWORDS[theme])


def build_digest(feeds: list[dict], fetch, days: int, now: datetime) -> tuple[str, dict]:
    since = now - timedelta(days=days)
    sections, stats = {}, {"flux": len(feeds), "en_erreur": [], "articles": 0}
    for feed in feeds:
        try:
            items = parse_feed(fetch(feed["url"]))
        except (httpx.HTTPError, ET.ParseError) as exc:
            stats["en_erreur"].append(f"{feed['source']} ({type(exc).__name__})")
            continue
        kept = [i for i in items if i["date"] and i["date"] >= since and relevant(i, feed)]
        for item in sorted(kept, key=lambda i: i["date"], reverse=True)[:8]:
            sections.setdefault(feed["theme"], []).append((feed, item))
            stats["articles"] += 1
    week = now.isocalendar()
    lines = [f"# Synthèse de veille — semaine {week.week} de {week.year}", "",
             f"Période : du {since:%d/%m/%Y} au {now:%d/%m/%Y}. {stats['articles']} articles retenus sur {stats['flux']} flux.",
             "Chaque article est à lire puis à annoter : *impact pour NutriPredict* (aucun, à surveiller, action).", ""]
    titles = {"reglementaire": "Réglementation (AI Act, RGPD, santé)", "securite": "Sécurité des applications LLM",
              "technique": "Technique (LLM, outils, bibliothèques)"}
    for theme in ("reglementaire", "securite", "technique"):
        lines += [f"## {titles[theme]}", ""]
        entries = sections.get(theme, [])
        if not entries:
            lines += ["Aucun article pertinent cette semaine.", ""]
        for feed, item in entries:
            link = f"[Lire l'article : {item['titre']}]({item['lien']})"
            lines += [f"### {item['titre']}", "", f"Source : {feed['source']}, {item['date']:%d/%m/%Y}. {link}", ""]
            if item["resume"]:
                lines += [f"> {item['resume']}", ""]
            lines += ["Impact pour NutriPredict : *à compléter*", ""]
    if stats["en_erreur"]:
        lines += ["## Flux indisponibles", "", *[f"- {name}" for name in stats["en_erreur"]], ""]
    return "\n".join(lines), stats


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--jours", type=int, default=7)
    args = parser.parse_args()
    with FEEDS.open(encoding="utf-8") as f:
        feeds = list(csv.DictReader(f))
    with httpx.Client(timeout=20, follow_redirects=True, headers={"User-Agent": "educational-rss-digest/1.0"}) as client:
        def fetch(url: str) -> str:
            response = client.get(url)
            response.raise_for_status()
            return response.text
        now = datetime.now(UTC)
        digest, stats = build_digest(feeds, fetch, args.jours, now)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    week = now.isocalendar()
    path = OUT_DIR / f"{week.year}-S{week.week:02d}.md"
    path.write_text(digest, encoding="utf-8")
    print(f"{stats['articles']} articles, {len(stats['en_erreur'])} flux en erreur -> {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
