# Anomaly detector (unsupervised learning)

An IsolationForest trained on the five vitals of `demo_vitals.csv` **without labels**, cut-off set so the 15% most unusual training readings would be flagged. Scores below are on patients it never saw (5-fold GroupKFold); the labels are used only to measure it.

| True status | Readings | Flagged as unusual | Share flagged |
|---|---|---|---|
| Normal | 1453 | 12 | 0.8% |
| Warning | 137 | 68 | 49.6% |
| Critical | 210 | 196 | 93.3% |

- Of all flagged readings, **96%** are truly Warning or Critical, although it never saw a label.
- The deployed supervised model misses **17** Critical readings across the five folds; the detector flags **8** of them, so they still reach the clinician as a review on the dashboard.
- Cut-off choice: flagging the 5% most unusual readings caught 0 of those misses with 1 Normal reading flagged; 10% caught 2 with 1; **15% catches 8 with 12 Normal readings flagged (0.8%)**; 20% catches 9 with 66. 15% is where it stops adding catches cheaply.
- Unusual readings become a **review, never a page**: the detector has no idea which kind of unusual is dangerous.
