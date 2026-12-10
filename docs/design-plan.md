# Design plan

**Name:** Oscar Saxon · **Student ID:** *(add yours)*

Updated 30 November 2026 to match what I built. Detail is in the linked files.

## 1. Your two comparisons (Output 1)
(1) Model type: baseline, logistic regression, decision tree, random forest and gradient boosting, judged mainly on recall for Critical on patients the model never saw, then false alarms, explainability and size. (2) Where processing happens: edge, cloud or split, judged on alert time, behaviour when the network drops, privacy, energy and ease of updating. See `docs/approaches.md`.

## 2. Data (R2, R7, R9)
Simulated only. The simulator sends one reading per patient per minute (heart rate, SpO2, blood pressure, temperature, glucose for diabetes). Labels come from a NEWS2-inspired points rule. Faults built in: 1% impossible glitches, 3% dropouts, 2% late by 5 minutes, 3% duplicates, one unknown patient. See `data/DATA_CARD.md`.

## 3. Your model (R3, Output 4)
Inputs: the vitals, risk level and diabetes status. Chosen model: random forest with median gap-filling and balanced class weights. Main measure: recall for Critical, target at least 0.90; achieved 0.895.

## 4. Architecture (R11)
Edge: wearable and phone (simulated), which log in with their own key, buffer and retry when offline. Cloud: three containers in Docker Compose: the Flask API (token check, adapter, contract, validate, de-duplicate, classify, own limits, safety net, store, page or review), the Flask dashboard, and the simulator. See `docs/architecture.png` and ADR 3.

## 5. Alerts, history and dashboard (R4, R6, R8, R10)
A Critical reading, a reading outside the clinician's own limits for that patient, or a single-vital emergency (the safety net) pages that patient's clinician with patient ID, vitals, time and reason; a Critical reading that is normal for that patient becomes a review. Readings, alerts, limits and the audit log are stored in SQLite on a Docker volume. The clinician logs in and sees their patients with risk group, latest status and missing-data flags, trend charts, alerts, and a form to set limits (with a reason) per patient.

## 6. Security and privacy (R5, R7)
Log-in with PBKDF2 password fingerprints and signed 15-minute tokens; role and ownership checked on every call (403 for another clinician's patient); secrets outside Git and images; access and audit logs. No names or real data; only IDs and vitals are stored. See `docs/threat-model.md` and `docs/dpia.md`.

## 7. The tension (Output 3)
Missed emergencies versus alarm fatigue: I tune for catching Critical readings, then use validation and de-duplication so glitches and resent messages never cause extra alerts. Also accuracy versus explainability (the forest beats simpler models but is harder to explain) and inclusion (patients without a smartphone or signal are left out).

## 8. Key assumptions
See `docs/assumptions.md` (A1 to A10).

## 9. Architecture sketch
`docs/architecture.png`

## 10. Biggest risk and plan B
Risk: joining the parts taking longer than planned. Plan B: a working version committed after each milestone, and the system can run without Docker (`python -m app.main` and the simulator), so the demo does not depend on Docker. A recorded demo is kept in case the live one fails.
