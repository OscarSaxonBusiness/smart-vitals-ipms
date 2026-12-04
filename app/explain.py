"""Why this alert? (my addition) Short, plain explanations a clinician can check against the vitals.

* For the model: which vitals CHANGE its answer. Each vital in turn is set back to a typical value; if the model then
  stops saying Critical, that vital is one of the reasons (a counterfactual explanation). A few extra predictions,
  only for readings the model calls Critical.
* For the anomaly detector: which vitals are furthest from ordinary readings, in standard deviations.
"""
import pandas as pd

TYPICAL = {"heart_rate": 72, "spo2": 97.0, "systolic_bp": 122, "diastolic_bp": 79, "temperature": 36.8, "glucose": 130}
UNITS = {"heart_rate": "bpm", "spo2": "%", "systolic_bp": "mmHg", "diastolic_bp": "mmHg", "temperature": "°C", "glucose": "mg/dL"}


def model_reasons(model, row, features):
    """The vitals that, set back to typical one at a time, stop the model saying Critical."""
    reasons = []
    for vital, typical in TYPICAL.items():
        value = row.get(vital)
        if vital not in features or value is None or pd.isna(value) or value == typical:
            continue
        changed = pd.DataFrame([{**row, vital: typical}], columns=features).astype(float)
        if str(model.predict(changed)[0]) != "Critical":
            reasons.append(f"{vital} {value:g} {UNITS[vital]}")
    return reasons


def unusual_vitals(detector, row, vitals, top=2):
    """The vitals furthest from ordinary readings (the detector's own scaler), with 'high' or 'low'."""
    scaler = detector.named_steps["standardscaler"]
    filled = detector.named_steps["simpleimputer"].transform(pd.DataFrame([row], columns=vitals))
    z = scaler.transform(filled)[0]
    order = sorted(range(len(vitals)), key=lambda i: -abs(z[i]))
    return [f"{vitals[i]} {row[vitals[i]]:g} ({'high' if z[i] > 0 else 'low'})" for i in order[:top]
            if row.get(vitals[i]) is not None and abs(z[i]) >= 2]
