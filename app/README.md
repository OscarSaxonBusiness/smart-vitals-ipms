# app/ (R1, R3, R4, R5, R6, R9, R10, R11)

The API (Flask, port 8000). To start it, use `python -m app.main` (after `python -m tools.create_users`), or `docker compose up`.

| File | What it does | From |
|---|---|---|
| `main.py` | The endpoints (`docs/api.md`): log-in, receive a reading (token → adapter → contract → sensor limits → dedupe → model → own limits + safety net → store → page or review), patient list with risk groups, history, limits with audit log, alerts, access log | Course starter; risk fields, safety net and alert reasons added by me |
| `auth.py` | Password fingerprints (PBKDF2, 600,000 rounds), signed tokens (JWT, HS256), who may do what, lockout | Course starter |
| `seams.py` | The adapter for app 2.0 (`SpO2` → `spo2`, mmol/L → mg/dL) and the contract check | Course starter |
| `limits.py` | Per-patient limits: page, review or nothing; **my rule safety net** (`red_flags`) | Course starter + mine (ADR 4) |
| `rules.py` | Sensor limits (systolic widened to 40: ADR 2), duplicate check, alert contents, status codes | Course class project |
| `risk.py` | **R1:** Low / Medium / High from conditions, age 75+ and paging history | Mine |
| `explain.py` | **Why this alert?** The vitals that change the model's answer, or the most unusual vitals for an anomaly review | Mine |
| `model_wrapper.py` | The improved model's tuned Critical threshold (ADR 7) | Mine |
| `healthcheck.py` | Used by Docker to check the API is up | Course starter |

The settings come from the environment variables (top of `main.py`): `MODEL_PATH` (`models/improved_model.joblib`), `SEAM` (`adapter`), `ALERTING` (`personal`), `SAFETY_NET` (`on`), `ANOMALY` (`on`), `SILENCE_MINUTES` (10), `TOKEN_MINUTES` (15). The API will refuse to start without the `SECRET_KEY`, or if either of the model files does not match its recorded SHA-256. `GET /patients` will also report on each patient's silence (minutes since the last reading, and since the last SpO2).
