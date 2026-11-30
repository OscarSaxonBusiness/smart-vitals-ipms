"""R1: put each patient into a Low, Medium or High risk group from their conditions, age and alert history."""

# Points for each condition (my design decision - explained in the report)
CONDITION_POINTS = {
    "heart failure": 3,
    "copd": 2,
    "diabetes": 1,
    "high blood pressure": 1,
}

# History: a patient with this many Critical alerts or more gets extra points
ALERTS_FOR_HISTORY_POINTS = 3
HISTORY_POINTS = 2


def risk_points(patient, recent_alerts=0):
    """Add up the points for one patient."""
    points = sum(CONDITION_POINTS.get(c, 0) for c in patient.get("conditions", []))
    if patient.get("age", 0) >= 75:
        points += 1
    if recent_alerts >= ALERTS_FOR_HISTORY_POINTS:
        points += HISTORY_POINTS
    return points


def risk_group(patient, recent_alerts=0):
    """Turn the points into Low, Medium or High."""
    points = risk_points(patient, recent_alerts)
    if points >= 4:
        return "High"
    if points >= 2:
        return "Medium"
    return "Low"
