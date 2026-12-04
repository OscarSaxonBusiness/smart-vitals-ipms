# Improved model: augmentation for the blind spots

5-fold GroupKFold on `demo_vitals.csv` (1800 real readings, 210 Critical). Augmented rows (800 calm readings with one vital pushed out of range, labelled by the teaching rule, 15% with SpO2 missing) are added to the training folds only. 'Probe blind spots' = values where the rule says Critical and the model trained on all data does not (`tools.probe_model`). The Critical threshold is chosen inside each training fold by an inner GroupKFold (the highest threshold whose inner recall reaches 0.90), so it is never tuned on the test patients.

| Model | Recall (Critical) | Precision (Critical) | Macro F1 | Balanced accuracy | Critical missed | False Critical | Recall, diabetes | Recall, no diabetes | Recall, SpO2 dropout | Thresholds chosen | Probe blind spots |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Forest (deployed until now) | 0.895 | 0.883 | 0.853 | 0.852 | 22 | 25 | 0.880 | 0.906 | 0.714 | - | 13 |
| Forest + augmentation | 0.867 | 0.905 | 0.880 | 0.874 | 28 | 19 | 0.843 | 0.882 | 0.681 | - | 0 |
| Forest + augmentation + threshold | 0.919 | 0.846 | 0.869 | 0.862 | 17 | 35 | 0.940 | 0.906 | 0.781 | 0.30, 0.35, 0.30, 0.35, 0.40 | 0 |
| Boosted trees + augmentation + threshold | 0.862 | 0.905 | 0.886 | 0.870 | 29 | 19 | 0.855 | 0.866 | 0.710 | 0.25, 0.25, 0.25, 0.25, 0.25 | 0 |

**Why some misses cannot be fixed:** 16 of the 210 Critical readings have no visible sign of being Critical: the vital that made them Critical is missing from the data (a dropout after labelling). Of the 17 Critical readings the deployed model misses, **12** are of this kind, so no model could catch them from what it receives. This is why the silence alarm and the anomaly detector matter.

Deployed: **Forest + augmentation + threshold** (`models/improved_model.joblib`, Critical threshold 0.40 chosen on all 60 patients the same way), see ADR 7.
