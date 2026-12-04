# ADR 8: An unsupervised anomaly detector raises reviews, never pages

**Status:** accepted
**Date:** 30 Nov 2026

## Context
Every model so far is supervised: it can only learn what my teaching rule labels as Critical. If the labels are wrong or incomplete, or a new kind of problem appears (a faulty sensor pattern, an app change), a supervised model has no way to notice. The module also asks for unsupervised learning.

## Options considered
1. No unsupervised component.
2. **IsolationForest** on the five vitals, trained **without labels**: it scores how unusual a reading is compared with ordinary readings.
3. Per-patient baselines (z-scores against each patient's own history): more personal, but needs days of history per patient that the simulator does not have.

## Decision
Option 2 (`experiments/anomaly_model.py` → `models/anomaly_model.joblib`, SHA-256 checked). A reading in the 15% most unusual of the training readings, that nothing else alerts on, becomes a **review** on the dashboard with its most unusual vitals ("because of heart_rate 45 (low)"). It never pages. `ANOMALY=off` switches it off.

## Evidence
On patients it never saw (5-fold GroupKFold; labels used only to measure it, `docs/results/anomaly_model.md`):
- It flags 93% of Critical, 50% of Warning and **0.8% of Normal** readings: 96% of what it flags is truly abnormal, without ever seeing a label.
- It flags **8 of the 17** Critical readings the supervised model misses.
- Cut-off: 5% caught 0 of those misses; 10% caught 2; **15% caught 8 with 12 Normal flagged**; 20% caught 9 with 66 Normal flagged.
- End to end: 9 extra reviews in 30 minutes for 20 patients; pages unchanged.

## Consequences
- **Better:** an independent check that does not depend on my labels; some missed emergencies still reach the clinician; covers "supervised and unsupervised learning" with evidence.
- **Worse:** "unusual" is not "dangerous": a fit athlete's low heart rate is unusual too, which is why it is a review, not a page. It is population-based, so a patient who is always unusual (P004's COPD) will be flagged often unless the clinician's own range covers it. API median response time rose from 15 to 32 ms with the detector and explanations (p95 94 ms), still far below what a clinician would notice.
