# Presentation and demonstration plan (Output 6, LO4)

Ten minutes, live. The day before: `docker compose down -v`, then `docker compose up --build`, log in at http://localhost:8080 and check the pages fill up (the simulator waits 0.2 s between readings, so it takes about 2 minutes). Keep a screen recording of the demo in case something fails, and the no-Docker commands from the README as plan B. Have the C01 and C02 passwords from `secrets/demo_passwords.txt` to hand.

| Minutes | What | Show |
|---|---|---|
| 1 | MedLink's problem: catch real emergencies at home without crying wolf on glitches. Smart Vitals in one sentence | Title slide |
| 2 | Architecture and key decisions: the edge/cloud split (ADR 3), the random forest with a rule safety net (ADR 4, 6), tokens (ADR 5) | `docs/architecture.png`, the end-to-end table |
| 4 | **Live demo:** (1) `docker compose up`: three containers start. (2) Log in as C01: own patients with risk groups; pages arriving, each saying why ("because of spo2 84 %"); P016 goes "Silent" after 09:18. (3) Open P004: SpO2 trend with its own COPD range shaded, pages marked, the audit log. (4) Set a limit for P016 with a reason: it appears in the audit log. (5) Log out, log in as C02: C01's patients are not there; typing `/patient/P004` gives "the API said no (403)". (6) `python -m tools.try_the_doors`: 17 of 17 | The running system |
| 2 | Results: recall for Critical 0.895 → **0.919** after retraining (baseline 0.000; accuracy misleads at 0.807 for "always Normal"); 13 blind spots → 0; diabetes recall 0.88 → 0.94; the anomaly detector (no labels, catches 8 of 17 misses); end to end 28 → 1 missed; 12 misses invisible in the data; automated tests | `model_comparison.png`, `end_to_end.md` |
| 1 | Ethics and limitations: simulated labels, lower recall for diabetes on one split, HTTP not HTTPS, no MFA, patients without smartphones; next steps | One slide |

**Questions to prepare for (short answers):**
- *Why this model?* After retraining it misses the fewest Critical readings (17 of 210 over five folds, recall 0.919) with no single-vital blind spots and no gap for diabetes; boosted trees with the same changes reached 0.862.
- *Why unsupervised as well?* It does not depend on my labels, so it can notice things the supervised model was never taught; it only raises reviews because unusual is not always dangerous.
- *How do you know why it alerted?* Each vital is set back to typical in turn; the ones that stop the model saying Critical are named on the alert.
- *Why this edge/cloud split?* Survives network drops and keeps glitches on the device; the model, history and dashboard update in one place.
- *What happens when the network drops?* The phone retries with exponential back-off and jitter; duplicates are ignored by `reading_id`.
- *What if the phone app changes?* The adapter translates known changes, the strict contract rejects unknown ones loudly, and the dashboard flags missing oxygen data.
- *How do you know an alert is not missed?* The simulator knows the true status of every reading: 1 Critical reading with no page in 614.
- *Who can see a patient's data?* Only their own clinician, with a valid token; admins see the access log, never vitals.
- *Is any real patient data used?* No. Everything is simulated.
