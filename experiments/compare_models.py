"""Output 1: compare model types fairly and justify the choice.

Every model is tested on patients it never saw, with 5-fold GroupKFold (each patient is in exactly one test fold),
so the scores are not one lucky split. Run from the project folder:   python -m experiments.compare_models
Writes docs/results/model_comparison.md and docs/results/model_comparison.png
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (ConfusionMatrixDisplay, accuracy_score, balanced_accuracy_score, confusion_matrix, f1_score,
                             precision_score, recall_score)
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "demo_vitals.csv"
OUT = ROOT / "docs" / "results"
LABELS = ["Normal", "Warning", "Critical"]

MODELS = {
    "Baseline (always Normal)": lambda: DummyClassifier(strategy="most_frequent"),
    "Logistic regression": lambda: make_pipeline(SimpleImputer(strategy="median"), StandardScaler(),
                                                 LogisticRegression(max_iter=2000, class_weight="balanced")),
    "Decision tree": lambda: make_pipeline(SimpleImputer(strategy="median"),
                                           DecisionTreeClassifier(max_depth=6, class_weight="balanced", random_state=42)),
    "Random forest (chosen)": lambda: make_pipeline(SimpleImputer(strategy="median"),
                                                    RandomForestClassifier(n_estimators=200, class_weight="balanced",
                                                                           random_state=42)),
    "Gradient boosting": lambda: HistGradientBoostingClassifier(class_weight="balanced", random_state=42),
}


def markdown_table(table):
    """A plain Markdown table (no extra packages needed)."""
    fmt = lambda v: f"{v:.3f}" if isinstance(v, float) else str(v)
    head = "| " + " | ".join(table.columns) + " |"
    rule = "|" + "---|" * len(table.columns)
    body = ["| " + " | ".join(fmt(v) for v in row) + " |" for row in table.itertuples(index=False)]
    return "\n".join([head, rule, *body])


def evaluate(make, X, y, groups):
    """Predict every row once, from a model that never saw that row's patient."""
    predicted = pd.Series(index=y.index, dtype=object)
    for learn, test in GroupKFold(n_splits=5).split(X, y, groups):
        model = make().fit(X.iloc[learn], y.iloc[learn])
        predicted.iloc[test] = model.predict(X.iloc[test])
    return predicted


def main():
    df = pd.read_csv(DATA).dropna(subset=["status"]).reset_index(drop=True)
    X, y, groups = df.drop(columns=["status", "patient_id"]), df["status"], df["patient_id"]
    rows, matrices, chosen = [], {}, None
    for name, make in MODELS.items():
        guess = evaluate(make, X, y, groups)
        rows.append({"Model": name,
                     "Recall (Critical)": recall_score(y, guess, labels=["Critical"], average="macro", zero_division=0),
                     "Precision (Critical)": precision_score(y, guess, labels=["Critical"], average="macro", zero_division=0),
                     "Accuracy": accuracy_score(y, guess),
                     "Balanced accuracy": balanced_accuracy_score(y, guess),
                     "Macro F1": f1_score(y, guess, average="macro", zero_division=0),
                     "Critical missed": int(((y == "Critical") & (guess != "Critical")).sum()),
                     "Critical called Normal": int(((y == "Critical") & (guess == "Normal")).sum()),
                     "False Critical alarms": int(((y != "Critical") & (guess == "Critical")).sum())})
        matrices[name] = confusion_matrix(y, guess, labels=LABELS)
        if "chosen" in name:
            chosen = guess
    table = pd.DataFrame(rows)
    print(table.round(3).to_string(index=False))

    OUT.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(1, len(matrices), figsize=(4 * len(matrices), 3.8))
    for ax, (name, m) in zip(axes, matrices.items()):
        ConfusionMatrixDisplay(m, display_labels=LABELS).plot(ax=ax, colorbar=False, cmap="Blues")
        ax.set_title(name, fontsize=10)
    fig.tight_layout()
    fig.savefig(OUT / "model_comparison.png", dpi=150)

    critical = int((y == "Critical").sum())
    lines = ["# Model comparison (Output 1)", "",
             f"Data: `{DATA.name}`, {len(df)} readings from {groups.nunique()} simulated patients, "
             f"{critical} of them Critical. Test: 5-fold GroupKFold by patient, so every score comes from patients "
             "the model never saw. Main measure: recall for Critical (target 0.90), because a missed Critical is a "
             "missed alert.", "",
             markdown_table(table), "",
             "![Confusion matrices](model_comparison.png)", "",
             "## Fairness check: does the chosen model work as well for every group?", "",
             "| Group | Patients | Critical readings | Recall (Critical) |", "|---|---|---|---|"]
    for column, names in [("risk_level", {1: "Risk level 1 (Low)", 2: "Risk level 2 (Medium)", 3: "Risk level 3 (High)"}),
                          ("diabetic", {0: "No diabetes", 1: "Diabetes"})]:
        for value, part in df.groupby(column):
            m = part.index
            recall = recall_score(y[m], chosen[m], labels=["Critical"], average="macro", zero_division=0)
            lines.append(f"| {names[value]} | {part['patient_id'].nunique()} | {int((y[m] == 'Critical').sum())} | {recall:.3f} |")
    lines.append("")
    (OUT / "model_comparison.md").write_text("\n".join(lines))
    print(f"\nWrote {OUT / 'model_comparison.md'} and model_comparison.png")


if __name__ == "__main__":
    main()
