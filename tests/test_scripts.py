"""Scripts de lancement : non-régression des défauts trouvés en les utilisant."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_start_ps1_reattaches_to_the_api_log():
    """« logs -f » s'arrête quand l'API redémarre : la fenêtre doit s'y rebrancher, sinon WSL et la pile s'arrêtent."""
    script = (ROOT / "scripts" / "start.ps1").read_text(encoding="utf-8")
    assert re.search(r"while \(\$true\) \{\s*& wsl\.exe [^\n]*logs -f", script)
