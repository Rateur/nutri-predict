"""Site de présentation : non-régression du nuage de points (onglets RFM et Deurenberg sans aucun point)."""
import importlib.util
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("site_build", ROOT / "site" / "build.py")
site_build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(site_build)
DATA = json.loads((ROOT / "site" / "assets" / "data" / "scatter.json").read_text(encoding="utf-8"))


def test_scatter_points_carry_every_method_and_the_mae_has_its_own_target():
    """Le script écrivait l'écart moyen dans le premier [data-mae] : le groupe de points du modèle, effacé au clic."""
    for t in (site_build.FR, site_build.EN):
        page = site_build.render(t, DATA)
        assert page.count('id="mae"') == 1 and "data-mae=" not in page
        values = re.findall(r'<circle [^>]*data-v="([^"]+)"', page)
        assert len(values) == len(DATA["points"])
        assert all(len(v.split()) == 1 + len(DATA["series"]) for v in values)


def test_scripts_never_leave_the_page_hidden():
    """Un élément SVG n'a pas de propriété hidden : « g.hidden = … » ne cachait ni ne montrait rien."""
    script = (ROOT / "site" / "src" / "main.js").read_text(encoding="utf-8")
    assert not re.search(r"\.hidden\s*=", script)
    assert 'getElementById("mae")' in script
    # L'ouverture : cachée sans script, chargée avant l'affichage, une fois par visite, jamais si le mouvement est réduit,
    # et finie au plus tard après 3,2 s même si une image ne se charge pas.
    opening = (ROOT / "site" / "src" / "opening.js").read_text(encoding="utf-8")
    assert "prefers-reduced-motion: reduce" in opening and "sessionStorage" in opening and "setTimeout(open, 3200)" in opening
    assert ".opening-screen { display: none; }" in (ROOT / "site" / "src" / "style.css").read_text(encoding="utf-8")
    for t in (site_build.FR, site_build.EN):
        page = site_build.render(t, DATA)
        assert page.index('opening.js"></script>') < page.index('main.js" defer')
        assert 'class="opening-screen" aria-hidden="true"' in page


def test_legal_notice_names_the_host_and_is_linked_from_every_page():
    """LCEN, art. 1-1 : un éditeur non professionnel anonyme publie au moins le nom et l'adresse de l'hébergeur."""
    for legal, page, href in ((site_build.LEGAL_FR, site_build.FR, "mentions-legales/"),
                              (site_build.LEGAL_EN, site_build.EN, "legal-notice/")):
        notice = site_build.render_legal(legal)
        assert "GitHub, Inc." in notice and "88 Colin P. Kelly Jr. Street, San Francisco, CA 94107" in notice
        assert "cookie" in notice
        assert f'href="{href}"' in site_build.render(page, DATA)


def test_demo_figures_say_the_profile_is_fictional():
    """Le profil de démonstration est fictif, et le site le dit à côté de chaque chiffre."""
    assert "fictif" in site_build.FR["hero_figure"] and "fictional" in site_build.EN["hero_figure"]
    assert "fictif" in (ROOT / "site" / "src" / "og.html").read_text(encoding="utf-8")
    for t in (site_build.FR, site_build.EN):
        assert "simulé" not in t["proof_b"] and "simulated" not in t["proof_b"]


def test_site_figures_come_from_their_source():
    """Un chiffre affiché dit d'où il vient : la courbe sort d'app/science.py, chaque mesure du tableau a sa source,
    et le trajet d'une question suit les vraies règles du coach (app/chatbot.py), réponse du garde-fou comprise."""
    from app.chatbot import GUARDRAIL_ANSWERS, check_guardrails
    from app.science import forecast_weight
    last = forecast_weight(72, -500, 365)[-1]
    page = site_build.render(site_build.FR, DATA)
    assert f"{last['hall']:.1f}".replace(".", ",") in page and f"{last['regle_7700']:.1f}".replace(".", ",") in page
    plain = lambda text: " ".join(text.replace(" ", " ").replace(" ", " ").split())  # noqa: E731
    for t in (site_build.FR, site_build.EN):
        measures = [line for _, lines in t["table"] for line in lines]
        assert all(url for what, _, _, url, _ in measures if what not in ("Aliments", "Foods"))
    for key, scenario in site_build.FR["route_scenarios"].items():
        stopped = scenario["normal"]["steps"][0][0] == "stop"
        assert (check_guardrails(scenario["q"]) is not None) == stopped, key
        if stopped:
            assert plain(scenario["normal"]["answer"]) == plain(GUARDRAIL_ANSWERS[check_guardrails(scenario["q"])])


def test_install_commands_work_as_copied():
    """Il manquait « cd nutri-predict » : le script n'existait pas dans le dossier courant, et le bouton copiait les
    commandes Windows et Linux ensemble."""
    for t in (site_build.FR, site_build.EN):
        blocks = re.findall(r"<pre><code>(.*?)</code></pre>", site_build.render(t, DATA), re.S)
        assert [block.splitlines()[:2] for block in blocks] == [
            ["git clone https://github.com/Rateur/nutri-predict", "cd nutri-predict"]] * 2
        assert [block.splitlines()[2:] for block in blocks] == [
            ["powershell -ExecutionPolicy Bypass -File scripts\\start.ps1"], ["bash scripts/start.sh"]]
        assert (ROOT / "scripts" / "start.ps1").exists() and (ROOT / "scripts" / "start.sh").exists()
