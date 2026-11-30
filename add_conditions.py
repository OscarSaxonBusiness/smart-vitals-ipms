"""One-off: give each simulated patient an age and conditions (R1). All invented, no real data.
Run from the project folder:  python add_conditions.py   (safe to run again)"""
import json
from pathlib import Path

from app.risk import risk_group, risk_points

EXTRA = {
    "P001": (81, ["heart failure", "high blood pressure"]),
    "P002": (54, ["diabetes"]),
    "P003": (67, ["copd"]),
    "P004": (68, ["copd"]),                                   # the COPD patient from Week 9 (SpO2 target 88-92%)
    "P005": (42, []),
    "P006": (58, ["high blood pressure"]),
    "P007": (61, ["diabetes"]),
    "P008": (35, []),
    "P009": (49, []),
    "P010": (46, ["diabetes"]),
    "P011": (70, ["high blood pressure"]),
    "P012": (72, ["recent heart surgery", "high blood pressure"]),   # two weeks after heart surgery (Week 9)
    "P013": (29, []),
    "P014": (63, ["diabetes", "high blood pressure"]),
    "P015": (84, ["heart failure"]),
    "P016": (79, ["copd"]),
    "P017": (51, []),
    "P018": (38, ["high blood pressure"]),
    "P019": (66, ["copd", "high blood pressure"]),
    "P020": (78, ["heart failure", "diabetes"]),
}

path = Path("data/patients.json")
patients = json.loads(path.read_text())
for pid, (age, conditions) in EXTRA.items():
    patients[pid]["age"] = age
    patients[pid]["conditions"] = conditions
    patients[pid].pop("risk_group", None)                    # worked out live by the API, from conditions AND history
path.write_text(json.dumps(patients, indent=1))

for pid, p in patients.items():
    print(pid, p["age"], p["conditions"], "->", risk_points(p), "points =", risk_group(p))
