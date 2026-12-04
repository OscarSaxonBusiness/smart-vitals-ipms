# API contract

How the other parts of the system (the phones/simulator and the dashboard) talk to the API. Since Milestone 3 every endpoint except `/health` and `/login` needs `Authorization: Bearer <token>`. Who may call what is decided by `can_access` in `app/auth.py`.

| Method and path | What it does | Who may call it | Success code | Error codes | Requirement |
|---|---|---|---|---|---|
| `POST /login` | Checks a username and password (PBKDF2 fingerprint) and returns a signed token: 15 minutes for clinicians | Anyone | 200 | 401 wrong username or password, 429 locked after 5 wrong tries | R5 |
| `GET /me` | Who this token belongs to, and their role | Any valid token | 200 | 401 | R5 |
| `POST /readings` | Adapts app 2.0 readings, checks the contract and sensor limits, ignores duplicates, asks the model and the anomaly detector, applies the patient's own limits and the rule safety net, stores it, and pages or reviews if needed. Replies with what was stored, `unusual`, and the `reason` (with "because of ...") | The patient's own phone | 201 (200 if a duplicate) | 401 no token, 403 another patient's phone, 422 unknown field or impossible value, 404 unknown patient | R2, R3, R4, R9 |
| `GET /patients?clinician=C01` | The clinician's own patients: risk group and points (R1), conditions, age, latest status, missing SpO2, own limits, pages, and the silence alarm (`silent`, `silent_minutes`, `spo2_silent_minutes`) | That clinician | 200 | 401, 403 another clinician | R1, R5, R8 |
| `GET /patients/{id}/readings` | One patient's readings, in time order, with each one's status and alert level | The patient's own clinician | 200 | 401, 403 | R6, R5, R8 |
| `GET /patients/{id}/thresholds` | The patient's own alert limits and the audit log of every change | The patient's own clinician | 200 | 401, 403, 404 | R10 |
| `PUT /patients/{id}/thresholds` | Sets one patient's own limits, e.g. `{"limits": {"spo2": [85, 100]}, "reason": "..."}`. Who comes from the token; the change, before, after and reason go in the audit log | The patient's own clinician | 200 | 401, 403, 404, 422 no reason or impossible range | R10, R5 |
| `GET /alerts?clinician=C01` (optional `&level=page`) | The clinician's alerts, each with its level (`page` or `review`), status, vitals, time and reason (`model: Critical · because of spo2 84 %`, `own limits: spo2`, `safety net: glucose`, `unusual reading (anomaly detector) · because of heart_rate 45 (low)`) | That clinician | 200 | 401, 403 | R4 |
| `GET /access-log` | Every log-in and every refusal: who, what, which patient, outcome | Admins only (no vitals) | 200 | 401, 403 | R5, R7 |
| `GET /health` | Is the API up, the model's labels, how many readings are stored | Anyone (used by Docker) | 200 | none | R11 |

## Fields in a reading (contract v1.4, plus what the adapter accepts)
`reading_id`, `patient_id`, `time`, `app_version`, `heart_rate`, `spo2`, `systolic_bp`, `diastolic_bp`, `temperature`, `glucose`, `glucose_unit`. App 2.0's `SpO2` is renamed to `spo2`, and glucose in `mmol/L` is converted to mg/dL (× 18), before the contract check. Any other field is rejected with 422.

## Example
```
POST /login
{"username": "P001", "password": "<the phone's key>"}
200  {"token": "eyJhbGciOiJIUzI1NiIs...", "role": "device", ...}

POST /readings                         Authorization: Bearer eyJhbGciOiJIUzI1NiIs...
{"reading_id": "P001-001", "patient_id": "P001", "time": "2026-11-17T09:00:00", "app_version": "1.4",
 "heart_rate": 72, "spo2": 98, "systolic_bp": 120, "diastolic_bp": 80, "temperature": 36.8, "glucose": null}
201  {"outcome": "created", "reading_id": "P001-001", "status": "Normal", "alert": false, "level": "none", "vitals": {...}}
```
