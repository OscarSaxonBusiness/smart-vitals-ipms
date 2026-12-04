# End-to-end results (Milestones 2 and 3)

Every run: `python -m app.main` with a fresh database, then `python -m simulator.send_readings` (30 minutes, 20 patients, faults on, five phones on app 2.0, C01 sets P004's and P012's limits first). 614 messages each time. Run on my laptop, 30 November 2026.

## 1 · Seam fault test (Week 9 Task C): what app 2.0 does to the API

| | `SEAM=none` (Week 8 API) | `SEAM=adapter` (default) |
|---|---|---|
| Stored (201) | 531 | 589 |
| Rejected (422) | 70 | 12 |
| Real readings rejected as impossible | **58** | 0 |
| Stored with SpO2 missing | **93** | 6 |
| Critical readings with no page | 26 | 1 |

- **Loud failure:** app 2.0 sends glucose in mmol/L (e.g. 6.0). The Week 8 API thinks 6.0 mg/dL is impossible and rejects it (422): 58 real readings lost, but at least someone sees the errors.
- **Silent failure:** app 2.0 renamed `spo2` to `SpO2`. The Week 8 API ignores the unknown field, sees "SpO2 missing", allows it (our own R9 rule), and the model fills in a normal value. 93 readings were stored without oxygen and looked fine. On the dashboard this shows as the **"No oxygen data"** flag, which is why the flag exists.
- The adapter translates both changes, and the strict contract then rejects anything else unknown.

## 2 · Alerting designs (Week 9 Task D, ADR 4)

| Alerting | Pages | False pages | Critical readings with no page |
|---|---|---|---|
| Model only (`ALERTING=model`) | 53 | 3 | 28 |
| Personal limits (`ALERTING=personal`, `SAFETY_NET=off`) | 69 | 3 | 12 |
| **Personal limits + my rule safety net** (default) | **80** | **3** | **1** |

Full summary of the default run: [`week9-local.txt`](week9-local.txt). Median response 14.7 ms, p95 21.4 ms.

## 2b · After improving the model (ADR 7), adding the anomaly detector (ADR 8) and the silence alarm

Same 614 readings. "Model only" = `ALERTING=model`, no safety net, no detector.

| Design | Pages | False pages | Critical readings with no page | Reviews |
|---|---|---|---|---|
| Old model only | 53 | 3 | 28 | 0 |
| **New model only** | 85 | 19 | **12** | 0 |
| Old model + own limits | 69 | 3 | 12 | 0 |
| **New model + own limits** (no safety net) | 81 | 4 | **1** | 15 |
| Old model + own limits + safety net | 80 | 3 | 1 | 0 |
| **Deployed: new model + own limits + safety net + anomaly detector** | **81** | **4** | **1** | **24** |

- The new model on its own halves the missed emergencies (28 → 12). With the clinicians' own limits it reaches 1 missed **without** the safety net, which the old model needed; the net is now a second layer.
- The new model calls P004's usual SpO2 of 88-92% Critical (the general rule), so her own range turns those into **reviews**: that is most of the 15 reviews, and why "model only" has 19 false pages.
- The anomaly detector adds 9 reviews and no pages.
- Median response 31.8 ms (p95 93.9 ms): slower than 14.7 ms, because each alert now runs a few extra predictions to explain itself.
- **Silence alarm:** with `OUTAGE=P016@18` (P016's phone stops at 09:18), 601 readings arrive and the dashboard flags "P016 · Silent 12 min" at the end of the run ([`dashboard_clinician.png`](dashboard_clinician.png)).

## 3 · Polling (Week 9 Task E)

The dashboard asks the API again every `REFRESH_SECONDS`. I chose **10 seconds**: a page reaches the screen in about 5 s on average and at worst 10 s, which is well inside the time a clinician needs to act, and 4 clinicians make 4 × 86,400 / 10 = **34,560 requests a day**. At 2 seconds that would be 172,800 a day for a few seconds' gain; for 2,000 clinicians at 10 s it would be 17.3 million a day, at which point push (Server-Sent Events) would be cheaper than polling.

## 4 · Security (Week 10)

`python -m tools.try_the_doors`: **17 of 17** doors behave as they should: [`week10-doors.txt`](week10-doors.txt).

## 5 · Screenshots

- Clinician page (C01): [`dashboard_clinician.png`](dashboard_clinician.png): risk groups, latest status, the silence alarm (P016), missing SpO2, own limits, pages, and why each alert fired ("model: Critical · because of spo2 92.1 %, temperature 38.7 °C").
- Patient page (P004): [`dashboard_patient.png`](dashboard_patient.png): SpO2 and heart-rate trends with pages marked, P004's own range shaded, the limits form and the audit log.
