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


def test_script_never_hides_svg_with_the_hidden_property():
    """Un élément SVG n'a pas de propriété hidden : « g.hidden = … » ne cachait ni ne montrait rien."""
    script = (ROOT / "site" / "src" / "main.js").read_text(encoding="utf-8")
    assert not re.search(r"\.hidden\s*=", script)
    assert 'getElementById("mae")' in script
