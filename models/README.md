# models/

| File | What it is |
|---|---|
| `improved_model.joblib` / `.json` | **The deployed classifier (ADR 7):** the same forest recipe, trained on the real readings plus 800 augmented single-vital readings, with a Critical threshold of 0.40 (`app/model_wrapper.py`). Made by `python -m experiments.improve_model`; card holds its SHA-256 |
| `anomaly_model.joblib` / `.json` | **The unsupervised anomaly detector (ADR 8):** an IsolationForest on five vitals, trained without labels, with its cut-off. Made by `python -m experiments.anomaly_model` |
| `first_model.joblib` | The first deployed model: median gap-filling, then a random forest (200 trees, balanced class weights), trained by `notebooks/01_first_model.ipynb` on `data/demo_vitals.csv`. About 4.4 MB |
| `first_model.json` | Its card: input columns, labels, an example reading, and its **SHA-256**. The API refuses to load the model if the file does not match |
| `second_model.joblib` / `.json` | Gradient-boosted trees from `notebooks/02_second_model.ipynb`, compared in the trust scorecard; not deployed (ADR 6) |

All saved with scikit-learn 1.9.1, pinned in `app/requirements.txt`. If you retrain on purpose, run `python -m tools.fingerprint_model` again. Never load a model file you did not make yourself: loading a joblib file can run code.
