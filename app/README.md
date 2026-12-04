# app/ (R1, R3, R4, R5, R6, R9, R10, R11)

The API (Flask, port 8000). Start it with `python -m app.main` (after `python -m tools.create_users`), or `docker compose up`.

| File | What it does | From |
|---|---|---|
| `main.py` | The endpoints (`docs/api.md`): log-in, receive a reading (token → adapter → contract → sensor limits → dedupe → model → own limits + safety net → store → page or review), patient list with risk groups, history, limits with audit log, alerts, access log | Course starter (Weeks 8-10); risk fields, safety net and alert reasons added by me |
| `auth.py` | Password fingerprints (PBKDF2, 600,000 rounds), signed tokens (JWT, HS256), who may do what, lockout | Week 10 starter |
| `seams.py` | The adapter for app 2.0 (`SpO2` → `spo2`, mmol/L → mg/dL) and the contract check | Week 9 starter |
| `limits.py` | Per-patient limits: page, review or nothing; **my rule safety net** (`red_flags`) | Week 9 starter + mine (ADR 4) |
| `rules.py` | Sensor limits (systolic widened to 40: ADR 2), duplicate check, alert contents, status codes | Week 8 class project |
| `risk.py` | **R1:** Low / Medium / High from conditions, age 75+ and paging history | Mine |
| `explain.py` | **Why this alert?** The vitals that change the model's answer, or the most unusual vitals for an anomaly review | Mine |
| `model_wrapper.py` | The improved model's tuned Critical threshold (ADR 7) | Mine |
| `healthcheck.py` | Used by Docker to check the API is up | Course starter |

Settings come from environment variables (top of `main.py`): `MODEL_PATH` (`models/improved_model.joblib`), `SEAM` (`adapter`), `ALERTING` (`personal`), `SAFETY_NET` (`on`), `ANOMALY` (`on`), `SILENCE_MINUTES` (10), `TOKEN_MINUTES` (15). The API refuses to start without `SECRET_KEY`, or if either model file does not match its recorded SHA-256. `GET /patients` also reports each patient's silence (minutes since the last reading, and since the last SpO2).
