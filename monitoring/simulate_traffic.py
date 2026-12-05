"""Bac à sable du monitoring (C11) : génère du trafic réaliste puis un trafic dérivé, et lit les métriques.

Phase 1 — profils tirés de la distribution d'entraînement (NHANES) : le score de dérive reste bas.
Phase 2 — profils plus âgés et plus lourds : le score de dérive dépasse 0,5, l'alerte DeriveDesEntrees
doit passer en « pending » dans Prometheus puis « firing » au bout de 30 minutes (ou tout de suite si l'on
abaisse temporairement le `for:` pour la démonstration).

Lancement : python monitoring/simulate_traffic.py --url http://localhost:8000 [--n 40]
"""
import argparse
import random
import re
import time

import httpx

PASSWORD = "bac-a-sable-mot-de-passe"  # noqa: S105 (compte jetable du bac à sable)


def profile(rng: random.Random, drifted: bool) -> dict:
    sex = rng.choice("FM")
    age = rng.randint(55, 85) if drifted else max(18, min(59, round(rng.gauss(38, 12))))
    height = rng.gauss(162 if sex == "F" else 175, 7)
    weight = rng.gauss(95 if drifted else (72 if sex == "F" else 86), 14)
    waist = rng.gauss(112 if drifted else (92 if sex == "F" else 98), 12)
    return {"sex": sex, "age": age, "weight_kg": round(max(40, min(220, weight)), 1),
            "height_cm": round(max(140, min(205, height)), 1), "waist_cm": round(max(60, min(170, waist)), 1)}


def drift_scores(client: httpx.Client) -> dict[str, float]:
    text = client.get("/metrics").text
    pattern = r'nutripredict_input_drift_score\{feature="(\w+)"\} ([\d.e+-]+)'
    return {feature: float(value) for feature, value in re.findall(pattern, text)}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--n", type=int, default=40, help="prédictions par phase")
    parser.add_argument("--pause", type=float, default=2.05, help="secondes entre deux appels (limite : 30/min)")
    args = parser.parse_args()
    rng = random.Random(42)
    with httpx.Client(base_url=args.url, timeout=10) as client:
        email = f"bac-a-sable-{rng.randint(0, 10**6)}@nutripredict.local"
        tokens = client.post("/api/v1/auth/register", json={"email": email, "password": PASSWORD, "health_consent": True})
        tokens.raise_for_status()
        headers = {"Authorization": f"Bearer {tokens.json()['access_token']}"}
        for phase, drifted in (("normale", False), ("dérivée", True)):
            for _ in range(args.n):
                client.post("/api/v1/coach/bodyfat", headers=headers, json=profile(rng, drifted)).raise_for_status()
                time.sleep(args.pause)
            scores = drift_scores(client)
            print(f"phase {phase:8s} : score de dérive max = {max(scores.values(), default=0):.2f} {scores}")


if __name__ == "__main__":
    main()
