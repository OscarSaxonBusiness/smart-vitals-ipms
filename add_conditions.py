"""One-off: give each simulated patient an age and conditions (R1). All invented, no real data."""
import json
from pathlib import Path
from app.risk import risk_group, risk_points

EXTRA = {
    "P001": (81, ["heart failure", "high blood pressure"]),
    "P002": (54, ["diabetes"]),
    "P003": (67, ["copd"]),
    "P004": (77, ["high blood pressure"]),
    "P005": (42, []),
    "P006": (58, ["high blood pressure"]),
    "P007": (61, ["diabetes"]),
    "P008": (35, []),
    "P009": (49, []),
    "P010": (46, ["diabetes"]),
    "P011": (70, ["high blood pressure"]),
    "P012": (72, ["heart failure", "copd"]),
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
    patients[pid]["risk_group"] = risk_group(patients[pid])
path.write_text(json.dumps(patients, indent=1))

for pid, p in patients.items():
    print(pid, p["age"], p["conditions"], "->", risk_points(p), "points =", p["risk_group"])
