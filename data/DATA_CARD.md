# Data card

**No real patient data is used anywhere** (brief, requirement 7). Every patient, clinician and reading is simulated.

| | |
|---|---|
| **Type** | Simulated by code. Two sets: `demo_vitals.csv` (training data for the model, from the course starter) and the live feed made by `simulator/send_readings.py` |
| **Licence and attribution** | Not an open dataset. Both generators come from the CMS22301 starter kit (Ravensbourne University London) |
| **How readings are made** | One reading per patient per minute: heart rate, SpO2, systolic and diastolic blood pressure, temperature, and glucose for patients with diabetes. Each patient has their own baseline (higher blood pressure for higher risk levels). Some patients have an "unwell spell" of 6 to 15 minutes in which several vitals move together, more likely the higher their risk level |
| **How labels are made** (Normal / Warning / Critical) | A points rule inspired by NEWS2 (Royal College of Physicians, 2017), invented for teaching, not a clinical score (`teaching_status` in the simulator). Heart rate < 50 or > 120: 2 points (> 100: 1). SpO2 < 91: 3 (< 94: 1). Systolic < 90 or > 200: 3 (< 100 or > 170: 1). Temperature > 39 or < 35.5: 2 (> 38: 1). Glucose < 70 or > 300: 3 (> 220: 1). Total 0 = Normal, 1 to 2 = Warning, 3 or more = Critical |
| **Patients and risk groups** | 20 patients in the live feed (`patients.json`), 5 per clinician (C01 to C04). Each has an age and conditions (heart failure, recent heart surgery, COPD, diabetes, high blood pressure) that give a Low, Medium or High risk group (R1, see `app/risk.py`): 4 High, 5 Medium, 11 Low before any pages; 3 or more pages add 2 points. 5 have diabetes. Two patients have a condition their clinician knows about (Week 9): P004 has COPD with a prescribed SpO2 target of 88-92%, and P012 is two weeks after heart surgery. The training set has 60 patients |
| **Problems built in to test R9** | Each reading: 1% impossible glitch, 3% one vital missing (dropout), 2% arrive 5 minutes late, 3% sent twice (resend). One reading from an unknown patient (P099). Five phones (P003, P007, P010, P015, P018) run app 2.0, which renames `spo2` to `SpO2` and sends glucose in mmol/L |
| **Rows and columns** | `demo_vitals.csv`: 1,800 rows (60 patients × 30 readings), 10 columns; 1,453 Normal, 137 Warning, 210 Critical. Live feed: 614 messages for 20 patients over 30 minutes |
| **Where it is stored** | Training data in `data/`. Live readings, alerts, limits, the audit log and the access log in SQLite (`smart_vitals.db`, or a Docker volume), which Git ignores |

## Columns
| Column | Meaning | Units | Notes |
|---|---|---|---|
| `patient_id` | Simulated patient | P001 ... | Used to split train and test by patient; never a model input |
| `risk_level` | Risk group as a number | 1 Low, 2 Medium, 3 High | Matches the group from `app/risk.py` for every patient (tested) |
| `diabetic` | Has diabetes | 0 or 1 | |
| `heart_rate` | Heart rate | beats per minute | Valid 20 to 240 |
| `spo2` | Blood oxygen saturation | % | Valid 70 to 100 |
| `systolic_bp` | Systolic blood pressure | mmHg | Valid 40 to 250 (widened from 60, see ADR 2) |
| `diastolic_bp` | Diastolic blood pressure | mmHg | Valid 30 to 150 |
| `temperature` | Body temperature | °C | Valid 30 to 43 |
| `glucose` | Blood glucose | mg/dL | Only for patients with diabetes; empty otherwise. App 2.0 sends mmol/L with `glucose_unit`; the adapter converts (× 18) |
| `status` | The label | Normal / Warning / Critical | From the points rule above |

## Known limitations
- The labels come from a rule, so the model mostly learns to copy that rule. High scores show it learned the rule, not that it would spot real deterioration.
- Vitals are independent random numbers around a baseline, apart from the unwell spells. Real bodies are more connected: movement, sleep, medication and skin tone (which affects SpO2 sensors) are not represented.
- Only four conditions and no ethnicity, sex or medication, so the fairness check can only compare risk levels and diabetes.
- 60 training patients is small; scores could change with a different set of simulated patients.
- **16 of the 210 Critical readings in `demo_vitals.csv` show no visible sign of being Critical**: the vital that made them Critical is missing (a dropout after labelling). No model can learn these; 12 of the 17 readings the improved model misses are among them.
- For ADR 7 the training folds are extended with 800 synthetic readings (a calm reading with one vital moved, labelled by the same rule). They are never used for testing.
