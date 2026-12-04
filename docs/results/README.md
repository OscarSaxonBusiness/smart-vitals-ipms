# Results

| File | What it shows | Made by |
|---|---|---|
| `first_model.md` | First random forest against the baseline on one split of unseen patients | `notebooks/01_first_model.ipynb` |
| `model_comparison.md` / `.png` | Five models on unseen patients (5-fold GroupKFold), confusion matrices, fairness by risk level and diabetes | `python -m experiments.compare_models` |
| `trust_scorecard.md` | Three models on validity, fairness, safety (SpO2 dropout), transparency, explainability and efficiency, and the decision | `notebooks/02_second_model.ipynb` |
| `improved_model.md` | The retrained forest against the old one and boosted trees: recall, fairness, SpO2 dropout, blind spots | `python -m experiments.improve_model` |
| `anomaly_model.md` | The unsupervised detector: what it flags, and what it adds to the model | `python -m experiments.anomaly_model` |
| `end_to_end.md` | Seam fault test, alerting designs with and without the safety net, polling choice, security | Simulator runs, 30 Nov |
| `week9-local.txt` | The simulator's summary for the default design | `python -m simulator.send_readings` |
| `week10-doors.txt` | 17 attacks against the running API and what it did | `python -m tools.try_the_doors` |
| `dashboard_clinician.png`, `dashboard_patient.png` | The dashboard as C01 | Screenshots |

Still to add from my own laptop: the Docker run of all three services, `pytest` passing, and a 403 when C02 opens C01's patient.
