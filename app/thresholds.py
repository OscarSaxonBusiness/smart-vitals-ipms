"""R10: alert thresholds a clinician can set for each of their patients.

The model decides Normal / Warning / Critical for every reading. On top of that, a clinician can set
their own limits for one patient (for example a lower SpO2 limit for a COPD patient). A reading outside
those limits raises a threshold alert, even if the model says it is fine.
"""

# The vitals a clinician can set limits for, with sensible starting values
DEFAULTS = {
    "heart_rate": [40, 130],
    "spo2": [92, 100],
    "systolic_bp": [90, 180],
    "temperature": [35.5, 38.5],
}


def clean(new):
    """Keep only known vitals with a valid [low, high] pair. Returns (thresholds, problems)."""
    thresholds, problems = {}, []
    for name, pair in (new or {}).items():
        if name not in DEFAULTS:
            problems.append(f"{name} is not a vital you can set a threshold for")
            continue
        try:
            low, high = float(pair[0]), float(pair[1])
        except (TypeError, ValueError, IndexError):
            problems.append(f"{name} needs two numbers: [low, high]")
            continue
        if low >= high:
            problems.append(f"{name}: low ({low}) must be below high ({high})")
            continue
        thresholds[name] = [low, high]
    return thresholds, problems


def breaches(reading, thresholds):
    """The list of vitals in this reading that are outside the patient's thresholds."""
    found = []
    for name, (low, high) in (thresholds or {}).items():
        value = reading.get(name)
        if value is not None and not (low <= value <= high):
            found.append(f"{name} = {value} (limits {low} to {high})")
    return found
