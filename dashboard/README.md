# dashboard/ (R1, R4, R5, R8, R9, R10)

The clinician dashboard (Flask, port 8080), from the Week 9 and 10 course starters, with my risk-group column. It never touches the database: it only asks the API, with the logged-in clinician's token, so the API's access rules protect it too.

- **Run:** `docker compose up --build`, then http://localhost:8080 (or `python -m dashboard.app` with the API running).
- **Log in:** `C01` to `C04` with the passwords `python -m tools.create_users` printed (also in `secrets/demo_passwords.txt`, never committed). The log-in lasts 15 minutes and lives in a signed, HTTP-only cookie.
- **Clinician page:** my patients with risk group (R1), latest status, last reading with the **silence alarm** ("Silent 12 min", "No SpO2 for 11 min"), missing SpO2 (flag above 50%), own limits, pages and condition; the latest alerts with level, and **why** each fired. Refreshes every 10 s (`REFRESH_SECONDS`).
- **Patient page:** latest reading, trend charts (gaps where data is missing; pages marked; own range shaded), the form to set this patient's limits with a reason, and the audit log of every change.
