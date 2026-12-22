<div align="center">
  <img src=".github/assets/logo.svg" width="112" height="112" alt="">
  <h1>NutriPredict</h1>
  <p>The nutrition coach that learns from your weigh-ins.</p>
  <p>
    <a href="https://github.com/Rateur/nutri-predict/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/Rateur/nutri-predict?style=flat-square&color=2B7534"></a>
    <a href="https://github.com/Rateur/nutri-predict/actions/workflows/ci.yml"><img alt="CI" src="https://img.shields.io/github/actions/workflow/status/Rateur/nutri-predict/ci.yml?branch=main&style=flat-square&label=CI"></a>
    <a href="https://github.com/Rateur/nutri-predict/actions/workflows/mlops.yml"><img alt="MLOps" src="https://img.shields.io/github/actions/workflow/status/Rateur/nutri-predict/mlops.yml?branch=main&style=flat-square&label=MLOps"></a>
    <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/github/license/Rateur/nutri-predict?style=flat-square&color=0F2A15"></a>
  </p>
  <p>🇬🇧 <b>English</b> · 🇫🇷 <a href="README.fr.md">Français</a> · <a href="https://nutri-predict.rateur.fr">Website</a></p>
</div>

![NutriPredict at work: the fictional demo profile's dashboard shows 2,630 kcal a day, estimated from 46 weigh-ins where the formula said 2,890, then the weigh-in trend and Hall's forecast; the coach answers "how much should I eat a day to reach my goal?" with the user's own numbers, through Gemma 4 running locally; last, the model's page with its error by group](.github/assets/demo.gif)

Nutrition apps set your calorie target with a formula, and even the most reliable one is more than 10% off for one adult in four to eight ([Frankenfield, 2013](https://pubmed.ncbi.nlm.nih.gov/23631843/)). NutriPredict measures what you really burn from your daily weigh-ins, estimates your body fat with a model trained on real scans, adapts its advice to your medical history, and answers your questions with a chatbot that cites its sources. The language model runs on your own computer.

> [!NOTE]
> NutriPredict is my project for the French RNCP 37827 certification, *AI developer* (Simplon, January 2027): see [For the jury](#for-the-jury). It is also a working app you can use for yourself: everything runs locally and your health data never leaves your machine. The interface is in French.

## What it does

- **Your real expenditure.** A Kalman filter starts from the formula and corrects it with your weigh-ins and meals, with a confidence band that narrows over time.
- **Body fat from a tape measure.** A model trained on 9,281 adults whose body fat was measured by DXA, then tested on 2,426 others: 15% more accurate than the published RFM formula.
- **A safe target.** Floors at 1,200 / 1,500 kcal, at most 1% of body weight lost per week, and advice adapted to diabetes, hypertension, thyroid, pregnancy or a past eating disorder.
- **A realistic forecast.** Hall's dynamic model (NIH): weight loss slows down as the body adapts, unlike the 7,700 kcal rule.
- **30,222 foods.** Ciqual 2025 (ANSES) and Open Food Facts, searchable by name or barcode.
- **A coach that doesn't make numbers up.** It calls the app's own tools, cites the page of the official guidelines, and steps aside for medical situations.

| Journal | Coach | The model |
|---|---|---|
| ![Food journal with search](docs/captures/03-journal.png) | ![The coach answering with Gemma 4 running locally, a cited page and a health guardrail](docs/captures/04-coach.png) | ![The model's page: accuracy, error by group, limits](docs/captures/05-modele.png) |

## Ask the coach

The coach answers in French, from your own data. For example:

- "What's my real expenditure?" It reads your weigh-ins.
- "How much should I eat each day to reach my goal?"
- "How many calories in 150 g of cooked white rice?" It looks the food up in Ciqual.
- "How many times a week should I eat fish?" It quotes the official guideline and links its page.
- "If I eat 300 kcal less a day, what will I weigh in 3 months?" It runs Hall's model.
- "My waist is 92 cm: what's my body fat?" It calls the body-fat model.

Questions outside nutrition get a polite no. Eating disorders, pregnancy, minors and extreme goals are caught before the language model sees the question, and get a referral instead of a calorie target.

## Run it

### With Docker, in one command

```powershell
powershell -ExecutionPolicy Bypass -File scripts\start.ps1   # Windows
```

```bash
bash scripts/start.sh      # Linux, WSL
```

The script checks Docker and creates `.env` with random secrets on the first run. It then starts PostgreSQL, imports the 30,222 foods and the demo profile, and runs the app, Prometheus, Alertmanager, a blackbox probe and Grafana from the [published image](https://github.com/Rateur/nutri-predict/releases). Finally, it checks that everything answers and prints the addresses. On Windows it also opens the browser and keeps a window showing the app's requests live. Everything listens on `127.0.0.1` only, and the database isn't published at all.

The language model stays outside Docker, on the machine itself. The Windows script starts [Ollama](https://ollama.com) with Gemma 4 26B on the graphics card, and a small relay lets the app reach it. In a container, Ollama would be capped by the memory of the WSL virtual machine; on the machine, it uses the GPU and all the RAM.

Useful options:
- `-SansIA` (`--sans-ia`): the coach answers with the same numbers, without generated text.
- `-Modele gemma4:12b-it-qat` (`--modele`): a smaller model.
- `-Build` (`--build`): rebuild the image from your code.

> [!TIP]
> If Docker runs inside WSL with the UFW firewall on, the script prints the two narrow rules to add once: one lets the browser reach the app, the other lets the app reach the relay. Ports `8000` and `3000` taken? Set `NUTRI_PORT` and `GRAFANA_PORT` in `.env`.

### Back up and restore

Each launch backs up the database into `sauvegardes/`: at most once a day, kept 30 days, never committed. By hand, from the project folder (on Windows, prefix with `wsl`):

```bash
bash scripts/sauvegarde.sh
bash scripts/restauration.sh      # the latest one; asks you to type RESTAURER
```

A restore runs in a single transaction, after a safety copy. Accounts deleted since the backup are deleted again.

> [!IMPORTANT]
> Keep a copy of `.env` (at least `ENCRYPTION_KEY`, `POSTGRES_PASSWORD` and `DEMO_PASSWORD`) in a password manager: without `ENCRYPTION_KEY`, a backup leaves heights, weights and medical history unreadable, by design. A copy off the machine goes on an encrypted drive. To hand the project over, use `git archive`, never a zip of the folder, which would include `.env` and `sauvegardes/`.

### Without Docker

On Windows, `.\scripts\demo.ps1` runs the app with SQLite on `localhost:8010`, Ollama included. Anywhere, with Python 3.13:

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env                                 # fill in the secrets (see the comments)
python -m pipeline.import_db && python -m app.seed_demo
uvicorn app.main:app                                 # http://localhost:8000, API docs on /docs
```

## How it's built

```mermaid
flowchart LR
    accTitle: How NutriPredict is built
    accDescr: Open data goes through a Python and DuckDB pipeline into PostgreSQL and into a scikit-learn model tracked in MLflow. One FastAPI service runs the model, the calculations, the interface and the coach. The coach's guardrails run before the language model, Gemma 4 on Ollama, which calls the service's tools. Prometheus, Alertmanager and Grafana watch the service. Everything but the language model runs in Docker Compose.

    data["Open data"] --> pipeline["Pipeline<br/>Python, DuckDB"]
    pipeline --> train["Training<br/>scikit-learn, MLflow"]
    pipeline -->|"30,222 foods"| db[("PostgreSQL 16")]
    train -->|"if it beats RFM"| api["FastAPI<br/>Kalman, Hall, body fat"]
    api <--> db
    api --> guard["Guardrails"] --> llm["Gemma 4<br/>Ollama, on the machine"]
    llm -.->|"tools"| api
    mon["Prometheus, Alertmanager,<br/>Grafana, probe"] --> api
```

A data pipeline turns open data (NHANES, Ciqual, Open Food Facts, Santé publique France) into clean datasets, with every rejection rule counted. The model is trained with scikit-learn and tracked in MLflow; it only ships if it beats the published formula. One FastAPI service runs the model, the calculations, the chatbot and a plain HTML/CSS/JS interface under 100 KB; everything but the language model runs in Docker Compose. Prometheus, Alertmanager and Grafana watch it all.

```mermaid
flowchart LR
    accTitle: CI/CD
    accDescr: On every push and pull request, ruff runs, then pytest on PostgreSQL 16 with at least 80% coverage, then a full launch with start.sh on a fresh machine and a Docker image that must start and answer. Monitoring configs and scripts are checked alongside. A version tag reruns the CI, then publishes the image on GHCR and the GitHub release. A change to the data or the model, and the 1st of each month, retrain and validate the model.

    push["Push, pull request"] --> ruff --> tests["pytest on PostgreSQL 16<br/>coverage ≥ 80%"]
    push --> configs["promtool, amtool,<br/>shellcheck"]
    tests --> launch["start.sh on a fresh machine<br/>backup, restore"]
    tests --> image["Docker image<br/>starts and answers"]
    tag["Tag v*"] --> ci["Same CI"] --> ghcr["Image on GHCR"] --> release["GitHub release"]
    change["Data or ml/ changed,<br/>1st of each month"] --> mlops["Data tests, training,<br/>validation, report"]
```

- **528 tests**, 90% coverage, run on PostgreSQL in CI. Every run is public in [Actions](https://github.com/Rateur/nutri-predict/actions).
- **Security**: 15-minute tokens with rotation, per-object access control, health data encrypted with AES-256-GCM, strict CSP, non-root image, OWASP API and LLM Top 10.
- **Monitoring**: the alert chain is tested end to end in Docker. Three real incidents, two of them found through it, are [documented](docs/incidents) with their fix and regression test.

## Which language model

Seven open models answered the demo's eight questions through the real chatbot, on an RTX 4070 with 8 GB:

| Model | Right tool | Correct answers | Median latency |
|---|---|---|---|
| **Gemma 4 26B** | 8/8 | 8/8 | 7.8 s |
| Ministral 3 8B | 8/8 | 8/8 | 6.5 s |
| Gemma 4 12B | 8/8 | 8/8 | 9.4 s |
| gpt-oss 20B | 8/8 | 6/8 | 7.6 s |

Correct means the number matches the app's own calculation or the official guideline. Three models get everything right. Gemma 4 26B was chosen: 8/8 in the last two test runs. Bigger isn't better: Ministral 8B scores 8/8, gpt-oss 20B 6/8. Full results in [docs/veille/modeles-locaux.md](docs/veille/modeles-locaux.md). Without a graphics card, the same code works with Mistral's API.

## For the jury

| Exam | Skills | Report |
|---|---|---|
| E1 · Collect, store and serve data | C1 to C5 | [E1.pdf](presentation/rapports/NutriPredict-E1.pdf) |
| E2 · Tech watch, benchmark, AI service | C6 to C8 | [E2.pdf](presentation/rapports/NutriPredict-E2.pdf) |
| E3 · Serve, integrate, monitor and deliver the model | C9 to C13 | [E3.pdf](presentation/rapports/NutriPredict-E3.pdf) |
| E4 · Design and build the application | C14 to C19 | [E4.pdf](presentation/rapports/NutriPredict-E4.pdf) |
| E5 · Monitor and solve an incident | C20, C21 | [E5.pdf](presentation/rapports/NutriPredict-E5.pdf) |

The [skills matrix](docs/competences.md) links each of the 21 skills to its proof. The [slides](presentation/NutriPredict-soutenance.pdf) and [speaker notes](presentation/NutriPredict-notes-orateur.pdf) are timed for 80 minutes. All documents are in French.

## Privacy

Your weight, measurements and medical history are encrypted in the database. With a local language model, no health data leaves your machine; only an unknown barcode is looked up on Open Food Facts. The app has no analytics, keeps no conversation text, and lets you export or delete everything from your account page.

## Versions

- **[2.4.0](https://github.com/Rateur/nutri-predict/releases/tag/v2.4.0)**: the coach starts from your own summary, and the forecast you ask for ("300 kcal less, in 3 months") is computed by the app, never by the language model. Search puts everyday foods first, the first day is guided, and a slow load no longer wipes what you are typing in the Journal. The reports can be read on the website.
- **[2.3.3](https://github.com/Rateur/nutri-predict/releases/tag/v2.3.3)**: a full review of the project. The coach's guardrails catch everyday wording, no weight loss is suggested below a BMI of 18.5, nothing carries over from one account to the next, and `/docs` works offline.
- **[2.3.2](https://github.com/Rateur/nutri-predict/releases/tag/v2.3.2)**: the interface no longer signs the user out when two calls renew the session at the same time (the Journal, 15 minutes after signing in).
- **[2.3.1](https://github.com/Rateur/nutri-predict/releases/tag/v2.3.1)**: the interface fixed after a WCAG 2.2 accessibility audit (visible focus, errors shown and tied to their fields, usable at 320 px, charts named by their numbers); in fallback mode, a question about a food is no longer taken for a question about the target.
- **[2.3](https://github.com/Rateur/nutri-predict/releases/tag/v2.3.0)**: a blackbox probe raises an alert when the database stops answering; the database is backed up at each launch and kept 30 days, and a restore re-applies deletions; the GDPR purge now runs at every start.
- **[2.2](https://github.com/Rateur/nutri-predict/releases/tag/v2.2.0)**: one command starts everything (`start.ps1`, `start.sh`); everything runs in Docker except the language model, which stays on the machine to use its graphics card.
- **[2.1](https://github.com/Rateur/nutri-predict/releases/tag/v2.1.0)**: the green identity, [the website](https://nutri-predict.rateur.fr), this README in two languages, and every page of a grouped citation checked.
- **[2.0](https://github.com/Rateur/nutri-predict/releases/tag/v2.0.0)**: rebuilt on measured data: the body-fat model, the Kalman filter, Hall's forecast, medical history, the coach with its tools and guardrails, monitoring and CI/CD.
- **[1.0](https://github.com/Rateur/nutri-predict/releases/tag/v1.0.0)** (October 2026): the first version, on simulated data. Kept for the record.

The work is tracked card by card on the [project board](https://github.com/users/Rateur/projects/4), with each card's branch, exam and skills.

## Contributing

NutriPredict is open source under the MIT license: fork it, learn from it, make it yours. Issues and pull requests are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md), and [SECURITY.md](SECURITY.md) to report a vulnerability privately. Coding agents start with [AGENTS.md](AGENTS.md).

## License

[MIT](LICENSE). Data: NHANES (public domain, CDC), Ciqual ([Licence Ouverte 2.0](https://www.etalab.gouv.fr/licence-ouverte-open-licence/), ANSES), Open Food Facts ([ODbL](https://opendatacommons.org/licenses/odbl/1-0/)), guidelines by Santé publique France.

NutriPredict gives estimates for information. It doesn't replace a doctor or a dietitian.

Made by [Valentin Périès](https://valentinperies.fr), looking for a two-year work-study contract in AI. If NutriPredict helps you, a star helps other people find it.
