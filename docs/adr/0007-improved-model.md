# ADR 7: Retrain the forest with single-vital examples and a tuned Critical threshold

**Status:** accepted (replaces the deployed model from ADR 1 and 6; the rule safety net in ADR 4 stays as a second layer)
**Date:** 30 Nov 2026

## Context
The deployed forest reached recall for Critical 0.895 (target 0.90), had 13-16 single-vital blind spots (`tools.probe_model`: glucose 45 called Normal, SpO2 80% called Warning), lower recall for patients with diabetes, and 0.71 recall when SpO2 drops out. ADR 4 covered the blind spots with a rule in the API, but the model itself still could not see them.

## Options considered
1. Keep the model; rely on the safety net (ADR 4).
2. **Augment** the training data: copy 800 calm readings, push one vital out of range, label the copy with the same teaching rule; 15% of the copies lose their SpO2.
3. Augmentation **plus a tuned Critical threshold**: say Critical when at least a set share of trees votes Critical. The threshold is chosen inside each training fold (inner GroupKFold, the highest threshold whose inner recall reaches 0.90), never on the test patients.
4. Boosted trees with the same augmentation and threshold.

## Decision
Option 3 (`experiments/improve_model.py` → `models/improved_model.joblib`, Critical threshold 0.40, wrapper in `app/model_wrapper.py`), deployed by default, with its SHA-256 checked before loading.

## Evidence
5-fold GroupKFold on 1,800 real readings, 210 Critical (`docs/results/improved_model.md`):

| | Forest (before) | + augmentation | **+ augmentation + threshold** | Boosted + both |
|---|---|---|---|---|
| Recall for Critical | 0.895 | 0.867 | **0.919** | 0.862 |
| Critical missed | 22 | 28 | **17** | 29 |
| False Critical | 25 | 19 | 35 | 19 |
| Recall, diabetes / no diabetes | 0.880 / 0.906 | 0.843 / 0.882 | **0.940 / 0.906** | 0.855 / 0.866 |
| Recall when SpO2 drops out | 0.714 | 0.681 | **0.781** | 0.710 |
| Probe blind spots | 13 | 0 | **0** | 0 |

End to end (614 readings, `ALERTING=model`, no safety net): Critical readings with no page **28 → 12**. With the clinicians' own limits it reaches **1 missed** even without the safety net, which the old model needed.

12 of the 17 remaining misses have **no visible sign** of being Critical: the vital that made them Critical is missing from the data. No model can catch these; the silence alarm and the anomaly detector (ADR 8) are the answer to missing data, not a better classifier.

## Consequences
- **Better:** meets the 0.90 target on unseen patients; no single-vital blind spots; the fairness gap for diabetes is gone (0.94 vs 0.91); better when the oximeter stops.
- **Worse:** 10 more false Critical readings out of 1,590 (0.6%); end to end, false pages 3 → 4. The augmented rows are labelled by my own teaching rule, so the model learns that rule even more closely: high scores here say little about real patients. The threshold adds one more setting to explain and to re-check whenever the model is retrained.
