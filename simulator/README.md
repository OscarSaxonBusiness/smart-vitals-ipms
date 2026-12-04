# simulator/ (R2, R9)

Plays the part of 20 patients' phones: `python -m simulator.send_readings` (or the `simulator` container). From the course starters (Weeks 8-10); I filled in `backoff_delay` (Week 7) and the token header.

- One reading a minute for 30 minutes: heart rate, SpO2, blood pressure, temperature, and glucose for patients with diabetes. Some patients have an unwell spell; P004 (COPD) and P012 (after heart surgery) behave as their conditions say.
- Faults built in to test R9: impossible glitches, dropouts, late readings, resent copies, an unknown patient, and five phones on app 2.0 (`APP_V2=on`).
- Each phone logs in with its own key (`secrets/device_keys.json`) and sends with its token; if the API cannot be reached it retries with exponential back-off and jitter.
- With `SEED_LIMITS=on`, clinician C01 first sets P004's and P012's own limits.
- My addition: `OUTAGE=P016@18` makes P016's phone stop sending at minute 18 (a flat battery), to show the silence alarm; `P016@10-20` stops it only for that window. Set in `docker-compose.yml` for the demo.
- It knows the true status of every reading, so it reports pages, false pages and Critical readings with no page.

How the data is made and its limits: `data/DATA_CARD.md`.
