"""Interface web (app/static) : non-régression de l'audit d'accessibilité (WCAG 2.2) et du renouvellement des jetons."""
import re
from html.parser import HTMLParser
from pathlib import Path

STATIC = Path(__file__).resolve().parents[1] / "app" / "static"
HTML = (STATIC / "index.html").read_text(encoding="utf-8")
CSS = (STATIC / "style.css").read_text(encoding="utf-8")
VARS = dict(re.findall(r"--([\w-]+): (#[0-9A-Fa-f]{6});", CSS))


class Tags(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = []

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


parser = Tags()
parser.feed(HTML)
TAGS = parser.tags
IDS = {attrs["id"] for _, attrs in TAGS if "id" in attrs}


def contrast(a, b):
    """Rapport de contraste WCAG entre deux couleurs #RRGGBB."""
    def luminance(color):
        r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
                   for c in (int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)))
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def css_color(selector, prop):
    value = re.search(re.escape(selector) + r" \{[^}]*?\b" + prop + r": ([^;]+);", CSS).group(1)
    return VARS[value[6:-1]] if value.startswith("var(") else value


def test_focus_outline_is_never_removed():
    """input:focus { outline: none } annulait :focus-visible : cases et boutons radio sans focus visible (2.4.7)."""
    assert "outline: none" not in CSS


def test_wide_tables_scroll_instead_of_hiding_columns():
    """À 320 px, le journal débordait et masquait protéines, glucides et lipides (1.4.10)."""
    assert not re.search(r"\.meals [^{]*\{[^}]*display: none", CSS)
    wrapped = re.findall(r'<div class="table-scroll" tabindex="0" role="region" aria-labelledby="([\w-]+)">\s*'
                         r'<table class="(\w+)">', HTML)
    assert wrapped == [("meals-title", "meals"), ("fairness-title", "fairness")]
    assert {"meals-title", "fairness-title"} <= IDS


def test_form_errors_are_tied_to_their_fields():
    """Les messages d'erreur n'étaient reliés à aucun champ ; l'inscription contournait la validation native (3.3.1)."""
    described = {attrs["aria-describedby"] for _, attrs in TAGS if "aria-describedby" in attrs}
    errors = [attrs for _, attrs in TAGS if "form-error" in attrs.get("class", "").split()]
    assert len(errors) == 4 and all(error.get("id") in described for error in errors)
    assert described <= IDS
    assert "novalidate" not in next(attrs for _, attrs in TAGS if attrs.get("id") == "register-form")


def test_charts_keep_their_numbered_name():
    """aria-labelledby vers la légende écrasait l'aria-label chiffré posé par le script (1.1.1)."""
    charts = [attrs for tag, attrs in TAGS if tag == "svg" and attrs.get("role") == "img"]
    assert len(charts) == 4
    assert all("aria-labelledby" not in chart and chart["aria-describedby"] in IDS for chart in charts)


def test_badges_and_chart_marks_are_contrasted():
    """Nutri-Score B, C et D sous 4,5:1 (1.4.3) ; points de pesée à 2,4:1 et bande d'intervalle à 1,25:1 (1.4.11)."""
    badges = dict(re.findall(r"\.ns-([A-E]) \{ background: (#[0-9A-Fa-f]{6}); \}", CSS))
    assert sorted(badges) == list("ABCDE")
    assert all(contrast(color, "#FFFFFF") >= 4.5 for color in badges.values())
    assert "opacity" not in re.search(r"\.series-raw \{([^}]*)\}", CSS).group(1)
    assert contrast(css_color(".series-raw", "fill"), VARS["fond"]) >= 3
    assert contrast(css_color(".series-band", "stroke"), VARS["fond"]) >= 3


def test_account_deletion_needs_a_fresh_confirmation():
    """Après une suppression en échec, returnValue restait à « confirm » : rouvrir la fenêtre puis Échap relançait la
    suppression (MDN, HTMLDialogElement.returnValue : Échap ne change pas la valeur de retour)."""
    script = (STATIC / "app.js").read_text(encoding="utf-8")
    opening = re.search(r'\$\("#delete-btn"\).*?showModal\(\)', script, re.S).group(0)
    assert 'returnValue = ""' in opening
    assert next(attrs for tag, attrs in TAGS if tag == "dialog")["role"] == "alertdialog"


def test_parallel_calls_share_one_token_refresh():
    """Le Journal lance deux appels ensemble : avec un jeton d'accès expiré, chacun renouvelait avec le même jeton de
    renouvellement ; le serveur voyait le second comme une réutilisation, révoquait toutes les sessions et déconnectait
    l'utilisateur (reproduit dans Chrome avec une API simulée : 2 renouvellements, puis 1 après correction)."""
    script = (STATIC / "app.js").read_text(encoding="utf-8")
    assert "refreshing ??=" in script and "refreshing = null" in script
    assert script.count('"/api/v1/auth/refresh"') == 1


def test_every_end_of_session_reloads_the_page():
    """Après déconnexion, le compte suivant lisait la conversation du précédent, et sa première question l'envoyait au
    modèle (reproduit dans Chrome). Recharger la page efface tout ; aucune sortie ne doit s'en passer."""
    script = (STATIC / "app.js").read_text(encoding="utf-8")
    end = re.search(r"function endSession\(.*?\n\}", script, re.S).group(0)
    assert 'sessionStorage.removeItem("np_refresh")' in end and "location.reload()" in end
    assert script.count('sessionStorage.removeItem("np_refresh")') == 1
    assert script.count("endSession(") == 5                 # la fonction, déconnexion, suppression, session expirée (deux fois)
    assert "form.reset()" in end                            # Firefox garde le contenu des champs d'un chargement à l'autre


def _function(name):
    script = (STATIC / "app.js").read_text(encoding="utf-8")
    return re.search(rf"(?:async )?function {name}\(.*?\n\}}", script, re.S).group(0)


def test_first_day_says_what_to_do_instead_of_drawing_one_point():
    """Premier jour (QA du 21/12) : un graphique d'un seul point, « Vos 1 pesées », et rien ne menait au bilan."""
    script, summary = (STATIC / "app.js").read_text(encoding="utf-8"), _function("renderSummary")
    assert {"first-days", "to-journal", "weight-later"} <= IDS
    assert '$("#first-days").hidden = !starting' in summary and "hist.length < 7" in summary
    assert "Vos ${d.pesees} pesées" not in script
    steps = re.search(r'id="first-days".*?</ol>', HTML, re.S).group(0)
    assert "chaque matin" in steps and "repas" in steps          # sans les repas, la mesure ne remplace jamais la formule
    assert 'location.hash = "#bilan"' in script                  # la première pesée mène au bilan


def test_journal_never_erases_what_is_being_typed():
    """Une pesée saisie avant la fin du chargement était effacée ; le rappel d'objectif disparaissait après une pesée."""
    journal = _function("loadJournal")
    assert "typed.has(" in journal and "turn !== journalTurn" in journal
    assert "/api/v1/coach/summary" in journal


def test_unreachable_server_is_said_in_plain_words():
    """« Failed to fetch » s'affichait tel quel, et un service qui redémarrait déconnectait l'utilisateur."""
    api = _function("api")
    assert re.search(r"try \{\s*response = await fetch", api) and "ne répond pas" in api
    script = (STATIC / "app.js").read_text(encoding="utf-8")
    assert "error.status !== 401" in re.search(r"function refreshTokens\(.*?\n\}", script, re.S).group(0)
