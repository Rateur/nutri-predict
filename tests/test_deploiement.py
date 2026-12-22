"""Configuration de lancement et chaîne MLOps : non-régression du QA du 21/12/2026."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_the_model_runs_on_one_thread():
    """Une prédiction porte sur une personne : avec un fil par cœur, elle attendait jusqu'à 15 s sur une machine chargée."""
    assert "OMP_NUM_THREADS=1" in read("Dockerfile")
    assert '$env:OMP_NUM_THREADS = "1"' in read("scripts/demo.ps1")


def test_the_container_lives_in_the_user_time_zone():
    """En UTC, une pesée faite entre minuit et 1 h (2 h l'été) était refusée comme « dans le futur »."""
    assert "ENV TZ=Europe/Paris" in read("Dockerfile")


def test_the_demo_without_docker_refreshes_its_profile():
    """demo.ps1 ne créait le profil qu'avec la base : le 8 janvier, celle du 5 décembre aurait affiché 2 882 ± 270."""
    script = read("scripts/demo.ps1")
    assert re.search(r"^& \$Python -m app\.seed_demo", script, re.M)                   # hors du bloc « première utilisation »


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
