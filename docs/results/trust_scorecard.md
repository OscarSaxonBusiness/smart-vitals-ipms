# Trust scorecard (30 Nov 2026)

Test set: 360 readings from 12 patients no model saw; 59 truly Critical.

| Row | first (notebook 01) | second (boosted trees) | straight line |
|---|---|---|---|
| Valid & reliable: recall for Critical | 0.814 | 0.797 | 0.695 |
| Valid & reliable: precision for Critical | 0.923 | 0.904 | 0.872 |
| Valid & reliable: balanced accuracy | 0.847 | 0.800 | 0.697 |
| Fair: recall, no diabetes (30 Critical) | 0.933 | 0.933 | 0.700 |
| Fair: recall, diabetes (29 Critical) | 0.690 | 0.655 | 0.690 |
| Fair: recall, risk level 1 / 2 / 3 | 0.91 / 0.69 / 0.79 | 0.77 / 0.77 / 0.83 | 0.68 / 0.77 / 0.67 |
| Safe: recall when SpO2 drops out | 0.780 | 0.881 | 0.102 |
| Transparent: 'at least 80% sure' Critical: readings, share right | 33, 0.97 | 45, 0.98 | 20, 1.00 |
| Explainable: the 3 inputs it leans on most | spo2, heart_rate, systolic_bp | spo2, heart_rate, systolic_bp | spo2, temperature, diastolic_bp |
| Efficient: ms to classify 1,000 readings | 20.7 | 15.3 | 2.6 |
| Efficient: file size (KB) | 4,343 | 1,035 | 3 |

## Decision

- **deploy:** first, with my rule safety net and per-patient limits
- **evidence:** Recall for Critical 0.814 (second 0.797, straight line 0.695); precision 0.923; balanced accuracy 0.847. Across 5 folds (experiments/compare_models.py) the forest also misses the fewest Critical readings: 22 of 210, against 30 for boosted trees.
- **worst_risk:** Patients with diabetes: recall 0.690 against 0.933 without diabetes on this split, and the probe shows glucose 45 is called Normal. Also SpO2 dropout: 0.780, where boosted trees reach 0.881.
- **safeguard:** A rule safety net in the API: SpO2 below 91, systolic below 90 or above 200, glucose below 70 or above 300 always page, unless the clinician set a personal range. End to end it cut Critical readings with no page from 12 to 1, with no extra false pages (3 before and after). The dashboard flags patients with no oxygen data.
