# Requirements checklist

Every requirement and required output from the assessment brief, in the brief's own order. Fill in the last three columns as you build: by the deadline every row should point to working code and to a test. The wording here is a summary: **the brief is the authority.**

## The system (rules and requirements)

| ID | The brief requires | Where in my system | Test (from `test-plan.md`) | Done |
|---|---|---|---|---|
| R1 | Patients grouped into Low, Medium and High risk, from their condition(s) and history | `app/risk.py`: condition points + age 75+ + paging history → Low / Medium / High; in `GET /patients` and on the dashboard | T14 | [x] |
| R2 | Sensor readings ingested continuously for each patient through an IoT-style feed (simulation is allowed) | `simulator/send_readings.py`: each phone logs in with its own key and posts one reading a minute to `POST /readings` | T1 | [x] |
| R3 | A machine learning model classifies each reading (or sequence of readings) as Normal, Warning or Critical | Improved random forest (`models/improved_model.joblib`: augmentation + tuned Critical threshold, recall 0.919, ADR 7) and an unsupervised anomaly detector (ADR 8), both SHA-256 checked; compared with 4 others (`experiments/compare_models.py`) and a trust scorecard (notebook 02) | T2, T15, T17, T18 | [x] |
| R4 | A Critical reading triggers an automated alert to the assigned clinician, with patient ID, the vitals and a timestamp | Pages and reviews (`app/limits.py`, `app/main.py`) to the assigned clinician with patient ID, vitals, time, reason and why (`app/explain.py`); rule safety net; dashboard alerts | T3, T15, T19 | [x] |
| R5 | Data stored securely and access-controlled: clinicians see only their own patients; a patient view (if built) shows only that patient | Log-in with PBKDF2 fingerprints and signed 15-minute tokens; role + ownership checks (`app/auth.py`); lockout; access log; dashboard log-in | T4, T16 | [x] |
| R6 | A history of readings and alerts is kept for each patient, for trends over time | SQLite on a Docker volume: readings, alerts, limits, audit log, access log; `GET /patients/{id}/readings` in time order | T5 | [x] |
| R7 | Data protection and confidentiality respected (e.g. UK GDPR); no real patient data at any stage | Simulated data only; data minimisation; secrets outside Git and images; DPIA (`docs/dpia.md`); threat model | T16, DPIA | [x] |
| R8 | Vital-sign trends shown over time (dashboard charts) | Dashboard trend charts per vital, gaps for missing data, pages marked, own range shaded (`dashboard/app.py`) | T6 | [x] |
| R9 | Missing, delayed or anomalous readings handled gracefully, without false or missing alerts | Adapter + contract (`app/seams.py`), sensor limits, missing vitals allowed and flagged, silence alarm (10 minutes), dedupe by `reading_id`, time-ordered history, phone back-off | T7–T11, T20 | [x] |
| R10 | An admin or clinician view to set alert thresholds for each patient | `PUT/GET /patients/{id}/thresholds`, own clinician only, reason required, audit log; page / review (`app/limits.py`); dashboard form | T12 | [x] |
| R11 | An architecture that uses emerging-technology principles (edge/cloud split, APIs, microservices, containers), with choices justified | Edge/cloud split; API, dashboard and simulator as three containers in `docker-compose.yml`, secrets per service; ADRs 1-6 | T13 | [x] |

## What you hand in (required outputs)

| ID | The brief requires | Outcome | Where | Done |
|---|---|---|---|---|
| Output 1 | A critical evaluation of at least two approaches (e.g. model types, or edge versus cloud), justifying your choice | LO1 | `docs/approaches.md`, `docs/results/model_comparison.md`, `docs/results/trust_scorecard.md`, report | [x] |
| Output 2 | A working IPMS: IoT-style ingestion, a trained and evaluated model, a clinician dashboard, in an appropriate architecture | LO2 | repository, `docker compose up`, demo | [x] |
| Output 3 | The ethical, security, privacy, sustainability and societal implications, and how your design addresses them | LO3 | `docs/ethics-security-checklist.md`, `docs/threat-model.md`, `docs/dpia.md`, report | [x] |
| Output 4 | Thorough testing, including model metrics (accuracy, precision, recall, F1, confusion matrix), with screenshots and test cases | | `docs/test-plan.md`, `tests/` (61 tests), `docs/results/` | [x] |
| Output 5 | A professional technical report with Harvard referencing: design, data and model decisions, assumptions, testing, limitations | LO3, LO4 | `docs/report/` | [ ] |
| Output 6 | A 10-minute presentation and demonstration of your working system | LO4 | `docs/report/presentation-plan.md` | [ ] |
