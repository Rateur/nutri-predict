# AGENTS.md

A guide for coding agents working on NutriPredict. Code comments, docs and commit messages are in French: keep them in French.

## Map

- `app/`: the FastAPI service. Routes in `app/routers/`, the coach in `chatbot.py`, the science in `science.py` (Mifflin-St Jeor, Kalman filter, Hall's model), tokens and encryption in `security.py`, metrics in `monitoring.py`, and the interface in `static/` (plain HTML, CSS and JS, no build step).
- `pipeline/`: extraction and cleaning of NHANES, Ciqual, Open Food Facts and Santé publique France; `python -m pipeline.import_db` loads the database.
- `ml/`: the body-fat model: training, metrics, error by group. Its card is `models/bodyfat_card.json`.
- `monitoring/`: Prometheus alert rules, Alertmanager and the Grafana dashboard.
- `veille/`: the tech watch digest and the local language model benchmark.
- `site/`: the website, built by `python site/build.py` into `site/dist/` and published by the Site workflow.
- `presentation/`: the slides and the E1 to E5 reports, generated from `docs/`.
- `docs/`: what the jury reads. `docs/competences.md` links each of the 21 skills to its proof.

## Rules

- Branch from `dev` (`feature/…`, `fix/…`, `docs/…`). `main` only receives releases.
- Before you push, run what CI runs: `ruff check app pipeline ml monitoring tests` and `pytest`.
- A bug fix comes with its regression test. A number shown to the user says where it comes from.
- Health data, `.env` values and the demo password never go into code, logs, tests or commits.
- The coach's guardrails run before the language model and stay deterministic. Its answers are rendered as text, never as HTML.
- When a count changes (tests, coverage, cards), update both READMEs, `docs/tests.md` and the reports together.
