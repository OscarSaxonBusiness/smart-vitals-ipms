"""The seam between the phones and the API (Week 9). Copy your answers from the class project, Steps 2a and 2b."""

VITALS = ["heart_rate", "spo2", "systolic_bp", "diastolic_bp", "temperature", "glucose"]

# The API contract (docs/api.md): every field a reading may contain. Anything else is a surprise.
KNOWN_FIELDS = {"reading_id", "patient_id", "time", "app_version", "glucose_unit", *VITALS}


def schema_problems(reading):
    """A list of fields the API does not know (an empty list means the reading matches the contract)."""
    problems = []
    for name in reading:                                # TODO: loop over the reading's field names
        if name not in KNOWN_FIELDS:                         # TODO: the set of fields in the API contract (above)
            problems.append(f"{name} is not a field in the API contract")
    return problems


def to_mg_dl(value, unit):
    """Blood glucose in mg/dL, whatever unit the phone used. 1 mmol/L of glucose is about 18 mg/dL."""
    if value is None:                                  # TODO: nothing to convert
        return None
    if unit == "mmol/L":
        return round(value * 18)                     # TODO: the conversion factor
    return value


def adapt(reading):
    """An adapter: turn a reading from app 2.0 into the contract the API was built for (you do not need to change this)."""
    reading = dict(reading)
    if "SpO2" in reading:                                   # app 2.0 renamed the field
        reading["spo2"] = reading.pop("SpO2")
    reading["glucose"] = to_mg_dl(reading.get("glucose"), reading.pop("glucose_unit", "mg/dL"))
    return reading
