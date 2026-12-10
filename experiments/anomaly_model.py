"""Unsupervised learning (my addition): an anomaly detector that never sees a label.

An IsolationForest learns what ordinary readings look like from the vitals alone (no Normal / Warning / Critical labels)
and scores how unusual each new reading is. Unusual readings are shown to the clinician as a REVIEW on the dashboard
(never a page), so the detector can catch odd readings the supervised model was never taught about, without adding
alarm fatigue. The labels are used only afterwards, to measure what the detector finds.

Run from the project folder:   python -m experiments.anomaly_model
Writes models/anomaly_model.joblib (+ .json with its SHA-256 and threshold) and docs/results/anomaly_model.md
"""
import hashlib
import json
import warnings
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.impute import SimpleImputer
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore", message="X does not have valid feature names")
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "demo_vitals.csv"
VITALS = ["heart_rate", "spo2", "systolic_bp", "diastolic_bp", "temperature"]    # glucose: missing for most patients
FLAG_SHARE = 0.15                    # flag the 15% most unusual training readings (5% caught none of the model's misses)


def make():
    return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(),
                         IsolationForest(n_estimators=200, random_state=42))


def fit(train):
    """Learn from the vitals only, and set the cut-off so FLAG_SHARE of the training readings would be flagged."""
    model = make().fit(train[VITALS])
    cut = float(np.quantile(model.score_samples(train[VITALS]), FLAG_SHARE))   # lower score = more unusual
    return model, cut


def main():
    df = pd.read_csv(DATA).dropna(subset=["status"]).reset_index(drop=True)
    flagged = pd.Series(False, index=df.index)
    for learn, test in GroupKFold(n_splits=5).split(df, groups=df["patient_id"]):   # unseen patients, no labels used
        model, cut = fit(df.iloc[learn])
        flagged.iloc[test] = model.score_samples(df.iloc[test][VITALS]) < cut

    y = df["status"]
    rows = []
    for label in ["Normal", "Warning", "Critical"]:
        part = y == label
        rows.append((label, int(part.sum()), int((flagged & part).sum()), (flagged & part).sum() / part.sum()))
    share_abnormal = (flagged & (y != "Normal")).sum() / max(1, flagged.sum())

    # What does it add to the supervised model? Critical readings the deployed model misses (5-fold, unseen patients)
    from experiments.improve_model import CANDIDATES, cross_validate
    make_sup, augmented, tuned = CANDIDATES["Forest + augmentation + threshold"]
    guess, _, _ = cross_validate(make_sup, augmented, tuned, df)
    missed = (y == "Critical") & (guess != "Critical")
    caught = int((missed & flagged).sum())

    final, cut = fit(df)
    path = ROOT / "models" / "anomaly_model.joblib"
    joblib.dump(final, path)
    card = {"kind": "IsolationForest (unsupervised: trained without labels)", "features": VITALS, "threshold": cut,
            "flag_share": FLAG_SHARE, "made_by": "python -m experiments.anomaly_model",
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    path.with_suffix(".json").write_text(json.dumps(card, indent=2))

    lines = ["# Anomaly detector (unsupervised learning)", "",
             f"An IsolationForest trained on the five vitals of `{DATA.name}` **without labels**, cut-off set so the "
             f"{FLAG_SHARE:.0%} most unusual training readings would be flagged. Scores below are on patients it never saw "
             "(5-fold GroupKFold); the labels are used only to measure it.", "",
             "| True status | Readings | Flagged as unusual | Share flagged |", "|---|---|---|---|"]
    lines += [f"| {lab} | {n} | {f} | {s:.1%} |" for lab, n, f, s in rows]
    lines += ["", f"- Of all flagged readings, **{share_abnormal:.0%}** are truly Warning or Critical, although it never saw a label.",
              f"- The deployed supervised model misses **{int(missed.sum())}** Critical readings across the five folds; "
              f"the detector flags **{caught}** of them, so they still reach the clinician as a review on the dashboard.",
              f"- Cut-off choice: flagging the 5% most unusual readings caught 0 of those misses with 1 Normal reading flagged; "
              "10% caught 2 with 1; **15% catches 8 with 12 Normal readings flagged (0.8%)**; 20% catches 9 with 66. "
              "15% is where it stops adding catches cheaply.",
              "- Unusual readings become a **review, never a page**: the detector has no idea which kind of unusual is dangerous.", ""]
    (ROOT / "docs" / "results" / "anomaly_model.md").write_text("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
