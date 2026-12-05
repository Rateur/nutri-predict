"""Tests de l'agrégateur de veille : lecture RSS et Atom, filtrage, synthèse, flux en panne."""
from datetime import UTC, datetime

import httpx

from veille.rss_digest import build_digest, parse_feed

RSS = """<?xml version="1.0"?><rss><channel>
<item><title>IA en contexte de soins : guide CNIL et HAS</title><link>https://www.cnil.fr/a</link>
<pubDate>Fri, 27 Nov 2026 10:00:00 +0100</pubDate>
<description>&lt;p&gt;Guide sur l&amp;amp;nbsp;IA et la santé&lt;/p&gt;</description></item>
<item><title>Trophées des classes</title><link>https://www.cnil.fr/b</link>
<pubDate>Mon, 30 Nov 2026 10:00:00 +0100</pubDate><description>Concours scolaire</description></item>
<item><title>Vieil article sur le RGPD</title><link>https://www.cnil.fr/c</link>
<pubDate>Mon, 01 Jun 2026 10:00:00 +0200</pubDate><description>RGPD</description></item>
</channel></rss>"""
ATOM = """<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom">
<entry><title>1.10.0</title><link href="https://github.com/x/releases/1.10.0"/><updated>2026-12-01T08:00:00Z</updated>
<content>Notes de version</content></entry></feed>"""
FEEDS = [{"theme": "reglementaire", "source": "CNIL", "url": "https://cnil/rss"},
         {"theme": "technique", "source": "scikit-learn", "url": "https://github.com/x/releases.atom"},
         {"theme": "securite", "source": "OWASP", "url": "https://owasp/feed"}]
NOW = datetime(2026, 12, 5, tzinfo=UTC)


def test_parse_rss_and_atom():
    rss = parse_feed(RSS)
    assert rss[0]["titre"].startswith("IA en contexte de soins") and rss[0]["resume"] == "Guide sur l IA et la santé"
    assert rss[0]["date"].year == 2026
    atom = parse_feed(ATOM)
    assert atom == [{"titre": "1.10.0", "lien": "https://github.com/x/releases/1.10.0",
                     "date": datetime(2026, 12, 1, 8, tzinfo=UTC), "resume": "Notes de version"}]


def test_digest_filters_by_theme_and_date_and_survives_a_broken_feed():
    pages = {"https://cnil/rss": RSS, "https://github.com/x/releases.atom": ATOM}

    def fetch(url):
        if url not in pages:
            raise httpx.ConnectError("hors ligne")
        return pages[url]

    digest, stats = build_digest(FEEDS, fetch, days=10, now=NOW)
    assert stats["articles"] == 2 and stats["en_erreur"] == ["OWASP (ConnectError)"]
    assert "### IA en contexte de soins" in digest            # mot-clé « santé », dans la période
    assert "Trophées" not in digest and "Vieil article" not in digest   # hors sujet / trop ancien
    assert "### 1.10.0" in digest                               # versions d'une dépendance : toujours gardées
    assert digest.startswith("# Synthèse de veille — semaine 49 de 2026")
