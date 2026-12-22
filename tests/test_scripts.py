"""Scripts de lancement : non-régression des défauts trouvés en les utilisant."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_start_ps1_reattaches_to_the_api_log():
    """« logs -f » s'arrête quand l'API redémarre : la fenêtre doit s'y rebrancher, sinon WSL et la pile s'arrêtent."""
    script = (ROOT / "scripts" / "start.ps1").read_text(encoding="utf-8-sig")
    # Windows PowerShell 5.1 lit un fichier sans BOM en ANSI : « Modèle » s'affichait « ModÃ¨le » pendant la démo.
    for name in ("start.ps1", "demo.ps1"):
        assert (ROOT / "scripts" / name).read_bytes().startswith(b"\xef\xbb\xbf"), name
    assert re.search(r"while \(\$true\) \{\s*& wsl\.exe [^\n]*logs -f", script)
    # Sous 5.1, « 2>$null » change un simple avertissement de WSL ou de Docker en erreur qui arrête le script.
    assert not re.search(r"wsl\.exe [^\n]*2>\s*\$null", script)
