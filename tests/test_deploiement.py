"""Configuration de lancement et chaîne MLOps : non-régression du QA du 21/12/2026."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_the_model_runs_on_one_thread():
    """Une prédiction porte sur une personne : avec un fil par cœur, elle attendait jusqu'à 15 s sur une machine chargée."""
    assert "OMP_NUM_THREADS=1" in read("Dockerfile")
    assert '$env:OMP_NUM_THREADS = "1"' in read("scripts/demo.ps1")


def test_reloading_the_supervision_keeps_its_restart_policy():
    """« docker compose kill », même avec HUP, marque le conteneur comme arrêté à la main : Docker ne le relançait plus."""
    script = read("scripts/start.sh")
    assert "compose kill" not in script
    assert "compose exec -T $service kill -HUP 1" in script


def test_a_refused_model_fails_the_mlops_workflow():
    """« python … | tee » rend le code de tee : la chaîne restait verte quand l'entraînement refusait le modèle.
    « shell: bash » ajoute pipefail (documentation GitHub Actions, jobs.<job_id>.steps[*].shell)."""
    workflow = read(".github/workflows/mlops.yml")
    assert "| tee" in workflow and "defaults:\n  run:\n    shell: bash\n" in workflow
