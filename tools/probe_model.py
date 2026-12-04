"""Probe your model (Week 9, Task D): change ONE vital at a time, keep the others normal, and see what the model says.

Run from the project folder:   python -m tools.probe_model
A star (*) marks a value where the teaching rule says Critical but your model does not: a blind spot to fix or to guard.
"""
import json
import warnings
from pathlib import Path

import joblib
import pandas as pd

from simulator.send_readings import teaching_status

ROOT = Path(__file__).resolve().parents[1]
CALM = {"heart_rate": 72, "spo2": 97.0, "systolic_bp": 122, "diastolic_bp": 79, "temperature": 36.8, "glucose": 130}
SWEEPS = {"spo2": [97, 94, 92, 90, 88, 86, 84, 82, 80],
          "heart_rate": [30, 40, 48, 60, 100, 110, 125, 140, 160],
          "systolic_bp": [70, 80, 88, 95, 120, 175, 190, 205, 220],
          "temperature": [34.5, 35.2, 36.8, 38.2, 38.8, 39.2, 40.0],
          "glucose": [45, 60, 68, 130, 230, 290, 320, 400]}


def probe(model, features, risk_level=2, diabetic=1):
    blind = 0
    print(f"Your model, one vital at a time (risk level {risk_level}, diabetic {diabetic}, everything else normal)\n")
    for vital, values in SWEEPS.items():
        cells = []
        for value in values:
            row = {**CALM, vital: value, "risk_level": risk_level, "diabetic": diabetic}
            said = str(model.predict(pd.DataFrame([row], columns=features).astype(float))[0])
            rule = teaching_status(row["heart_rate"], row["spo2"], row["systolic_bp"], row["temperature"], row["glucose"])
            star = "*" if rule == "Critical" and said != "Critical" else " "
            blind += star == "*"
            cells.append(f"{value:>5}: {said[:4]}{star}")
        print(f"{vital:<12}" + "  ".join(cells))
    print(f"\n{blind} values where the teaching rule says Critical and your model does not (*).")
    return blind


if __name__ == "__main__":
    warnings.filterwarnings("ignore", message="X does not have valid feature names")
    import sys
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "models" / "improved_model.joblib"   # ADR 7: the deployed model
    print(f"Model: {path.name}")
    probe(joblib.load(path), json.loads(path.with_suffix(".json").read_text())["features"])
