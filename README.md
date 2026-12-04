# Smart Vitals: Intelligent Patient Monitoring System

> A prototype that streams simulated patient vital signs, classifies each reading as Normal, Warning or Critical, pages the assigned clinician when it matters, and shows trends on a log-in-protected clinician dashboard.

**Student:** Oscar Saxon · **Module:** CMS22301 Intelligent Systems and Emerging Technologies · Ravensbourne University London

## What it does
MedLink clinicians monitor patients at home through a wearable. Every reading is checked, translated if it comes from the newer phone app, de-duplicated and classified by a machine learning model. Each patient is placed in a Low, Medium or High risk group from their conditions, age and alert history. A reading **pages** the patient's own clinician when the model says Critical, when it breaks a limit that clinician set for that patient, or when one vital is in a range that is dangerous on its own (a rule safety net for the model's blind spots); a reading that is unusual but normal *for that patient* becomes a **review** on the dashboard instead. Clinicians log in and see only their own patients.

## Architecture
![Architecture](docs/architecture.png)

The wearable and phone (the edge) are simulated: each phone logs in with its own key, and retries with exponential backoff and jitter when the network drops. The cloud side is three containers started by Docker Compose:
- **API** (Flask, port 8000): token check, adapter and contract check, sensor limits, de-duplication, the improved random forest and an unsupervised anomaly detector (both SHA-256 checked before loading), per-patient limits, the rule safety net, a plain-language reason for every alert, storage in SQLite on a volume, audit and access logs.
- **Dashboard** (Flask, port 8080): log-in, the clinician's patients with risk group, the silence alarm and data-quality flags, trend charts, alerts with why each one fired, and a form to set a patient's own limits.
- **Simulator**: plays 20 patients' phones for 30 minutes, with faults built in and five phones on app 2.0.

Key decisions: [`docs/adr/`](docs/adr/) (1 first model, 2 blood-pressure limit, 3 edge/cloud split, 4 rule safety net, 5 log-in and tokens, 6 model choice, 7 improved model, 8 anomaly detector). API contract: [`docs/api.md`](docs/api.md). Threat model and DPIA: [`docs/threat-model.md`](docs/threat-model.md), [`docs/dpia.md`](docs/dpia.md).

## How the requirements are met
See [`docs/requirements-checklist.md`](docs/requirements-checklist.md): each requirement, where it is implemented, and the test that proves it.

## Data
Simulated by code, with labels from a points rule inspired by NEWS2: [`data/DATA_CARD.md`](data/DATA_CARD.md). No real patient data is used.

## Model and results
Five models compared on patients they never saw (5-fold GroupKFold, 1,800 readings, 210 Critical): [`docs/results/model_comparison.md`](docs/results/model_comparison.md). Trust scorecard for three models (one split): [`docs/results/trust_scorecard.md`](docs/results/trust_scorecard.md).

| Measure (5 folds) | Baseline (always Normal) | My model (random forest) | My target |
|---|---|---|---|
| Recall for Critical | 0.000 | 0.895 | 0.90 |
| Precision for Critical | 0.000 | 0.883 | |
| F1 (macro) | 0.298 | 0.853 | |
| Balanced accuracy | 0.333 | 0.852 | |
| Accuracy | 0.807 | 0.948 | not used: always saying Normal already scores 0.807 |

**Improved model (ADR 7)**, same 5 folds: recall for Critical **0.919** (target met), 17 missed (was 22), recall for patients with diabetes 0.94 (was 0.88), **0 single-vital blind spots** (was 13). Of the 17 it still misses, 12 have no visible sign of being Critical in the data at all. Details: [`docs/results/improved_model.md`](docs/results/improved_model.md). **Unsupervised anomaly detector (ADR 8)**: trained without labels, 96% of what it flags is truly abnormal, and it catches 8 of the 17 misses as reviews: [`docs/results/anomaly_model.md`](docs/results/anomaly_model.md).

The whole system, end to end (614 readings with faults, app 2.0 phones): **1** Critical reading with no page (28 with the old model alone, 12 with the new one alone), **4** false pages, **0** duplicate pages, a silence alarm for a phone that stops, **17 of 17** security "doors" hold. Details: [`docs/results/end_to_end.md`](docs/results/end_to_end.md).

## How to run it
First time, in the project folder:
```bash
pip install flask pandas matplotlib joblib scikit-learn==1.9.1 requests pytest pyyaml
python -m tools.fingerprint_model models/improved_model.joblib   # only if you retrain: the API refuses a model whose SHA-256 differs
python -m tools.create_users          # writes .env and secrets/ (never committed) and prints the demo passwords
python -m pytest                      # 61 tests
```
With Docker Desktop:
```bash
docker compose up --build             # API :8000, dashboard :8080, simulator
```
Open <http://localhost:8080> and log in as `C01` with the password `create_users` printed (also in `secrets/demo_passwords.txt`). Stop with `Ctrl + C`, then `docker compose down` (`down -v` also deletes the stored readings).

Without Docker, three terminals: `python -m app.main`, `python -m dashboard.app`, `python -m simulator.send_readings` (on Windows, if the simulator cannot reach the API, first set `$env:API_URL="http://127.0.0.1:8000"`).

Other tools: `python -m tools.probe_model` (blind spots; add `models/first_model.joblib` to see the old ones), `python -m tools.try_the_doors` (security checks against the running API), `python -m experiments.compare_models` (Output 1), `python -m experiments.improve_model` (ADR 7), `python -m experiments.anomaly_model` (ADR 8), `notebooks/02_second_model.ipynb` (trust scorecard). Switches for comparisons: `SAFETY_NET=off`, `ANOMALY=off`, `ALERTING=model`, `MODEL_PATH=models/first_model.joblib`; `OUTAGE=P016@18` makes one phone go quiet (set in `docker-compose.yml` for the demo).

## Assumptions and limitations
See [`docs/assumptions.md`](docs/assumptions.md). In short: the labels come from a rule I designed, so the model mostly re-learns that rule (the augmentation and the safety net use the same rule), and high scores say little about real patients; 12 Critical readings in the data have no visible sign of being Critical; traffic inside Docker is plain HTTP; there is no multi-factor authentication or token revocation; nothing is deleted automatically. This is a teaching prototype, **not a medical device**.

## Use of AI tools and other sources
In line with the university's rules on the use of AI, I used Claude (Anthropic) as a tutor and assistant during this project:
- **Explaining and guiding:** it explained the starter code, the class projects and errors, and helped me plan the work. I filled in the Week 8 blanks in `app/rules.py` and the simulator myself, with its hints; for the Docker files, `app/risk.py`, and the Week 9 and Week 10 blanks (`app/seams.py`, `app/limits.py`, `app/auth.py`, the dashboard, compose and notebook 02) it gave me the answers.
- **Code it drafted, which I reviewed, ran and tested:** the risk groups (`app/risk.py`, `add_conditions.py`, the risk column on the dashboard), the rule safety net and alert reasons in `app/limits.py` and `app/main.py`, the improved model (`experiments/improve_model.py`, `app/model_wrapper.py`), the anomaly detector (`experiments/anomaly_model.py`), the explanations (`app/explain.py`), the silence alarm (API, dashboard and the simulator's `OUTAGE` option), `tests/test_project.py`, `experiments/compare_models.py` and the architecture diagram.
- **Writing:** it drafted the documentation files from my results and decisions, which I then edited.

The project decisions (Smart Vitals, the edge/cloud split, the blood-pressure limit fix, keeping the random forest with a safety net) are mine, and I ran and checked every result reported here. The course starter kits for Weeks 8, 9 and 10 (Ravensbourne University London, CMS22301: the API, seams, limits, log-in, dashboard, simulator, tools, notebooks 01 and 02, and the Week 8 to 10 tests) are acknowledged as the course team's work.

## References
Harvard style: [`docs/report/references.md`](docs/report/references.md).
