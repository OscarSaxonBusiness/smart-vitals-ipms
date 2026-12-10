# Smart Vitals: Intelligent Patient Monitoring System

> This is a prototype that streams simulated patient vital signs and then decides whether each reading is Normal, Warning or Critical. It then pages the assigned clinician when it needs to. It also shows trends on a log-in-protected dashboard for clinicians.

**Student:** Oscar Saxon · **Module:** CMS22301 Intelligent Systems and Emerging Technologies · Ravensbourne University London

## What it does
The Smart Vitals project is an intelligent monitoring system for medical patients for the company MedLink, which is a simulated home care provider. Every patient has a wearable device which sends 5 vital signs a minute to their phone, which then sends them to a cloud API, which will classify the readings as Normal, Warning or Critical, and finally pages clinicians if necessary.

The clinician's own limits for a patient will always come first, and then the model. Then there is a rule safety net that pages for values dangerous on their own (for example SpO2 below 91), unless the clinician has set a personal range based on each patient's own circumstances. Clinicians then get to see only their own patients, along with the risk groups, any alerts and their reasoning, and trend charts, as well as the ability to set limits with a required reason for each patient.

## Architecture
![Architecture](docs/architecture.png)

The edge computing on the wearable and phone collects, and then the cloud decides. There are 3 Docker containers that run under Docker Compose: the Flask API, the clinician dashboard, as well as a simulator playing 20 phones. The data is then stored in SQLite, on a Docker volume. The secrets are passed as Compose secrets and are never committed to Git.

The readings come from the wearable through to the phone, which then sends them to the cloud, or more specifically the API, which will run every step of the pipeline. The dashboard only reaches the data through the API and will need the clinician's token to view it.

Key decisions: [`docs/adr/`](docs/adr/) (1 first model, 2 blood-pressure limit, 3 edge/cloud split, 4 rule safety net, 5 log-in and tokens, 6 model choice, 7 improved model, 8 anomaly detector). API contract: [`docs/api.md`](docs/api.md). Threat model and DPIA: [`docs/threat-model.md`](docs/threat-model.md), [`docs/dpia.md`](docs/dpia.md).

## How the requirements are met
See [`docs/requirements-checklist.md`](docs/requirements-checklist.md): each requirement, where it is implemented, and the test that proves it.

## Data
All of the training data comes from 60 patients and 1,800 simulated readings from all of them. The Normal, Warning and Critical labels come from a points rule that was inspired by NEWS2. Therefore, the model largely learns that rule. No real patient data is used. Details: [`data/DATA_CARD.md`](data/DATA_CARD.md).

## Model and results
Five models compared on patients they never saw (5-fold GroupKFold, 1,800 readings, 210 Critical): [`docs/results/model_comparison.md`](docs/results/model_comparison.md). Trust scorecard for three models (one split): [`docs/results/trust_scorecard.md`](docs/results/trust_scorecard.md).

| Measure (5 folds) | Baseline (always Normal) | My model (random forest) | My target |
|---|---|---|---|
| Recall for Critical | 0.000 | 0.895 | 0.90 |
| Precision for Critical | 0.000 | 0.883 | |
| F1 (macro) | 0.298 | 0.853 | |
| Balanced accuracy | 0.333 | 0.852 | |
| Accuracy | 0.807 | 0.948 | not used: always saying Normal already scores 0.807 |

**Improved model (ADR 7).** I then used a probing tool, which found 13 blind spots in the first forest. For example, a glucose of 45 mg/dL was called Normal when it should have been Critical. Retraining then closed all of these blind spots. Due to these changes, recall is now above the 0.90 target (0.919). However, this comes at the cost of having more false Critical alarms. Of the 17 readings still missed, 12 of them show no sign of being Critical, as the deciding vital is missing from the data. An unsupervised anomaly detector that is trained without labels then flags 93% of Critical readings but only 0.8% of Normal ones, and catches 8 of those 17 as reviews. Details: [`docs/results/improved_model.md`](docs/results/improved_model.md), [`docs/results/anomaly_model.md`](docs/results/anomaly_model.md).

**End to end.** Each run will send 614 messages. Of these, 78 will truly be Critical. The deployed system missed just 1 of them (28 with the old model alone, 12 with the new one alone), with 4 false pages out of 81. There were no duplicate pages, and the median response time was 31.8 milliseconds. All 17 security tests behaved as intended. Details: [`docs/results/end_to_end.md`](docs/results/end_to_end.md).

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
All data and all labels are simulated. This means high scores show that the model has learned a rule, not that it detects real deterioration. 60 training patients is also a very small sample. If this was to really be deployed, it would need HTTPS security, as well as multi-factor log-ins and clinical validation of labels and thresholds. Finally, a real clock would need to be used, with an alert when every phone goes quiet, as well as medical device approval. This is a teaching prototype, **not a medical device**. Full list: [`docs/assumptions.md`](docs/assumptions.md).

## Use of AI tools and other sources
I used the example class files provided in the module to help my work apart from this all of the coding, planning and testing is all of my work and there was no use of AI involved

## References
Harvard style: [`docs/report/references.md`](docs/report/references.md).
