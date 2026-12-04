"""Improving the model (my addition after Milestone 3): fix the blind spots that tools.probe_model found.

The problem: in the training data, a Critical reading almost always has SEVERAL vitals out of range together (an unwell
spell), so the forest learned "Critical = many things wrong". On its own, one very low SpO2 or glucose was never seen,
so the model calls SpO2 80% "Warning" and glucose 45 "Normal" (16 blind spots).

The fix tried here: data augmentation. Copy some calm training readings, push ONE vital into an abnormal range, and
label the copy with the same teaching rule that labelled the original data. Some copies also lose their SpO2, so the
model also learns from sensor dropouts. Augmented rows are only ever added to the TRAINING folds: every score below
is still measured on real readings from patients the model never saw (5-fold GroupKFold).

Run from the project folder:   python -m experiments.improve_model
Writes models/improved_model.joblib (+ .json with its SHA-256) and docs/results/improved_model.md
"""
import hashlib
import json
import warnings
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import balanced_accuracy_score, f1_score, precision_score, recall_score
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline

from app.model_wrapper import CriticalThreshold
from simulator.send_readings import teaching_status
from tools.probe_model import CALM, SWEEPS

warnings.filterwarnings("ignore", message="X does not have valid feature names")
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "demo_vitals.csv"
FEATURES = ["risk_level", "diabetic", "heart_rate", "spo2", "systolic_bp", "diastolic_bp", "temperature", "glucose"]

# Where one vital can go when we push it out of range: wide enough to cover both sides of every threshold in the rule
RANGES = {"heart_rate": (25, 180), "spo2": (75, 100), "systolic_bp": (60, 230), "temperature": (34.0, 41.0),
          "glucose": (35, 450)}


def label(row):
    glucose = None if pd.isna(row["glucose"]) else row["glucose"]
    return teaching_status(row["heart_rate"], row["spo2"], row["systolic_bp"], row["temperature"], glucose)


def augment(train, n=800, dropout_share=0.15, seed=0):
    """n extra readings: a calm reading with ONE vital pushed somewhere in its range, labelled by the teaching rule."""
    rs = np.random.RandomState(seed)
    calm = train[train["status"] == "Normal"]
    rows = []
    for _ in range(n):
        r = calm.iloc[rs.randint(len(calm))].copy()
        vitals = [v for v in RANGES if v != "glucose" or r["diabetic"] == 1]
        vital = vitals[rs.randint(len(vitals))]
        low, high = RANGES[vital]
        r[vital] = round(rs.uniform(low, high), 1)
        if vital == "systolic_bp":
            r["diastolic_bp"] = round(0.55 * r[vital] + rs.normal(12, 5))
        r["status"] = label(r)
        rows.append(r)
    extra = pd.DataFrame(rows)
    gone = extra.sample(frac=dropout_share, random_state=seed).index    # some copies lose their SpO2 (sensor dropout)
    extra.loc[gone, "spo2"] = np.nan
    return pd.concat([train, extra], ignore_index=True)


forest = lambda: make_pipeline(SimpleImputer(strategy="median"),
                               RandomForestClassifier(n_estimators=200, class_weight="balanced", random_state=42))
boosted = lambda: HistGradientBoostingClassifier(class_weight="balanced", random_state=42)
CANDIDATES = {                                         # name: (model, augmented?, tuned Critical threshold?)
    "Forest (deployed until now)": (forest, False, False),
    "Forest + augmentation": (forest, True, False),
    "Forest + augmentation + threshold": (forest, True, True),
    "Boosted trees + augmentation + threshold": (boosted, True, True),
}


THRESHOLDS = [0.5, 0.45, 0.4, 0.35, 0.3, 0.25]
TARGET_RECALL = 0.90


def choose_threshold(make, train):
    """Pick the Critical threshold using the TRAINING patients only (an inner GroupKFold): the highest threshold
    (fewest false alarms) whose inner recall for Critical reaches the target; if none does, the lowest."""
    chance = pd.Series(index=train.index, dtype=float)
    for learn, check in GroupKFold(n_splits=4).split(train, train["status"], train["patient_id"]):
        inner = augment(train.iloc[learn])
        model = make().fit(inner[FEATURES], inner["status"])
        chance.iloc[check] = model.predict_proba(train.iloc[check][FEATURES])[:, list(model.classes_).index("Critical")]
    truth = train["status"] == "Critical"
    for t in THRESHOLDS:
        if (chance[truth] >= t).mean() >= TARGET_RECALL:
            return t
    return THRESHOLDS[-1]


def fit(make, augmented, tuned, train):
    data = augment(train) if augmented else train
    model = make().fit(data[FEATURES], data["status"])
    return CriticalThreshold(model, choose_threshold(make, train)) if tuned else model


def cross_validate(make, augmented, tuned, df):
    """Every real reading predicted once, by a model that never saw its patient; also with SpO2 removed."""
    guess, dropped, chosen = pd.Series(index=df.index, dtype=object), pd.Series(index=df.index, dtype=object), []
    for learn, test in GroupKFold(n_splits=5).split(df, df["status"], df["patient_id"]):
        model = fit(make, augmented, tuned, df.iloc[learn])
        chosen.append(getattr(model, "threshold", None))
        X = df.iloc[test][FEATURES]
        guess.iloc[test] = model.predict(X)
        dropped.iloc[test] = model.predict(X.assign(spo2=np.nan))
    return guess, dropped, chosen


def blind_spots(model):
    count = 0
    for vital, values in SWEEPS.items():
        for value in values:
            row = {**CALM, vital: value, "risk_level": 2, "diabetic": 1}
            said = str(model.predict(pd.DataFrame([row], columns=FEATURES).astype(float))[0])
            count += label(pd.Series(row)) == "Critical" and said != "Critical"
    return count


def main():
    df = pd.read_csv(DATA).dropna(subset=["status"]).reset_index(drop=True)
    y, rows = df["status"], []
    for name, (make, augmented, tuned) in CANDIDATES.items():
        guess, dropped, chosen = cross_validate(make, augmented, tuned, df)
        diabetic = df["diabetic"] == 1
        final = fit(make, augmented, tuned, df)
        rows.append({"Model": name,
                     "Recall (Critical)": recall_score(y, guess, labels=["Critical"], average="macro", zero_division=0),
                     "Precision (Critical)": precision_score(y, guess, labels=["Critical"], average="macro", zero_division=0),
                     "Macro F1": f1_score(y, guess, average="macro"),
                     "Balanced accuracy": balanced_accuracy_score(y, guess),
                     "Critical missed": int(((y == "Critical") & (guess != "Critical")).sum()),
                     "False Critical": int(((y != "Critical") & (guess == "Critical")).sum()),
                     "Recall, diabetes": recall_score(y[diabetic], guess[diabetic], labels=["Critical"], average="macro", zero_division=0),
                     "Recall, no diabetes": recall_score(y[~diabetic], guess[~diabetic], labels=["Critical"], average="macro", zero_division=0),
                     "Recall, SpO2 dropout": recall_score(y, dropped, labels=["Critical"], average="macro", zero_division=0),
                     "Thresholds chosen": ", ".join(f"{t:.2f}" for t in chosen) if tuned else "-",
                     "Probe blind spots": blind_spots(final),
                     "_model": final})
        print(f"{name}: done")
    table = pd.DataFrame(rows)
    show = table.drop(columns="_model")
    print(show.round(3).to_string(index=False))

    chosen = table.loc[table["Model"] == "Forest + augmentation + threshold", "_model"].iloc[0]
    path = ROOT / "models" / "improved_model.joblib"
    joblib.dump(chosen, path)
    card = {"target": "status", "labels": sorted(y.unique()), "features": FEATURES,
            "trained_on": f"{DATA.name} ({len(df)} readings, 60 patients) + 800 augmented single-vital readings",
            "critical_threshold": chosen.threshold,
            "made_by": "python -m experiments.improve_model",
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    path.with_suffix(".json").write_text(json.dumps(card, indent=2))

    fmt = lambda v: f"{v:.3f}" if isinstance(v, float) else str(v)
    lines = ["# Improved model: augmentation for the blind spots", "",
             f"5-fold GroupKFold on `{DATA.name}` ({len(df)} real readings, {int((y == 'Critical').sum())} Critical). "
             "Augmented rows (800 calm readings with one vital pushed out of range, labelled by the teaching rule, "
             "15% with SpO2 missing) are added to the training folds only. 'Probe blind spots' = values where the rule "
             "says Critical and the model trained on all data does not (`tools.probe_model`). The Critical threshold is chosen "
             "inside each training fold by an inner GroupKFold (the highest threshold whose inner recall reaches 0.90), so it "
             "is never tuned on the test patients.", "",
             "| " + " | ".join(show.columns) + " |", "|" + "---|" * len(show.columns)]
    lines += ["| " + " | ".join(fmt(v) for v in r) + " |" for r in show.itertuples(index=False)]
    visible = df.apply(label, axis=1)
    hidden = (y == "Critical") & (visible != "Critical")
    best_guess, _, _ = cross_validate(*CANDIDATES["Forest + augmentation + threshold"], df)
    best_missed = (y == "Critical") & (best_guess != "Critical")
    lines += ["", f"**Why some misses cannot be fixed:** {int(hidden.sum())} of the {int((y == 'Critical').sum())} Critical "
              "readings have no visible sign of being Critical: the vital that made them Critical is missing from the data "
              f"(a dropout after labelling). Of the {int(best_missed.sum())} Critical readings the deployed model misses, "
              f"**{int((best_missed & hidden).sum())}** are of this kind, so no model could catch them from what it receives. "
              "This is why the silence alarm and the anomaly detector matter."]
    lines += ["", f"Deployed: **Forest + augmentation + threshold** (`models/improved_model.joblib`, Critical threshold "
              f"{chosen.threshold:.2f} chosen on all 60 patients the same way), see ADR 7.", ""]
    (ROOT / "docs" / "results" / "improved_model.md").write_text("\n".join(lines))
    print(f"\nSaved {path.relative_to(ROOT)} and docs/results/improved_model.md")


if __name__ == "__main__":
    main()
