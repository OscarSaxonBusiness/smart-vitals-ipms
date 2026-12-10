# Model comparison (Output 1)

Data: `demo_vitals.csv`, 1800 readings from 60 simulated patients, 210 of them Critical. Test: 5-fold GroupKFold by patient, so every score comes from patients the model never saw. Main measure: recall for Critical (target 0.90), because a missed Critical is a missed alert.

| Model | Recall (Critical) | Precision (Critical) | Accuracy | Balanced accuracy | Macro F1 | Critical missed | Critical called Normal | False Critical alarms |
|---|---|---|---|---|---|---|---|---|
| Baseline (always Normal) | 0.000 | 0.000 | 0.807 | 0.333 | 0.298 | 210 | 210 | 0 |
| Logistic regression | 0.714 | 0.802 | 0.812 | 0.698 | 0.656 | 60 | 12 | 37 |
| Decision tree | 0.767 | 0.880 | 0.895 | 0.804 | 0.767 | 49 | 12 | 22 |
| Random forest (chosen) | 0.895 | 0.883 | 0.948 | 0.852 | 0.853 | 22 | 10 | 25 |
| Gradient boosting | 0.857 | 0.882 | 0.954 | 0.839 | 0.858 | 30 | 11 | 24 |

![Confusion matrices](model_comparison.png)

## Fairness check: does the chosen model work as well for every group?

| Group | Patients | Critical readings | Recall (Critical) |
|---|---|---|---|
| Risk level 1 (Low) | 32 | 92 | 0.902 |
| Risk level 2 (Medium) | 16 | 56 | 0.893 |
| Risk level 3 (High) | 12 | 62 | 0.887 |
| No diabetes | 37 | 127 | 0.906 |
| Diabetes | 23 | 83 | 0.880 |
