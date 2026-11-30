"""Per-patient alert limits (requirement 10). Copy your answers from the class project, Steps 2c and 2d."""

# The textbook normal ranges behind the teaching labels (not clinical advice)
NORMAL = {"heart_rate": (50, 100), "spo2": (94, 100), "systolic_bp": (100, 170),
          "temperature": (35.5, 38.0), "glucose": (70, 220)}


def breaches(reading, limits):
    """The vitals outside THIS patient's own alert limits (set by their clinician)."""
    out = []
    for name, (low, high) in limits.items():
        value = reading.get(name)
        if value is None:                 # a missing vital cannot breach a limit
            continue
        if not (low <= value <= high):     # TODO: as in problems_in (Week 8)
            out.append(name)
    return out


def alert_level(model_status, reading, personal):
    """'page' (call the clinician), 'review' (show on the dashboard) or 'none'."""
    if breaches(reading, personal):                          # outside this patient's own limits: always page
        return "page"
    if model_status != "Critical":
        return "none"
    unusual = [name for name, (low, high) in NORMAL.items()
               if reading.get(name) is not None and not (low <= reading[name] <= high)]
    if unusual and all(name in personal for name in unusual):      # TODO: whose limits make these vitals normal FOR THIS PATIENT?
        return "review"                                       # normal FOR THIS PATIENT: show it, do not call
    return "page"


# ---- My addition (Week 9 Task D): a rule safety net for the model's blind spots ----
# tools/probe_model.py showed the model misses single-vital emergencies: with everything else normal it calls
# SpO2 80% "Warning" and glucose 45 mg/dL "Normal". On its own, each of these scores 3 points in the teaching rule,
# which makes the reading Critical. So these readings always page, whatever the model says.
RED_FLAGS = {"spo2": (91, None), "systolic_bp": (90, 200), "glucose": (70, 300)}     # (page below, page above)


def red_flags(reading, personal):
    """Vitals in a range that is Critical on its own. A vital with a personal range from the clinician is left to that
    range instead (e.g. P004's COPD target of 88-92% SpO2), so the safety net never overrides the clinician."""
    out = []
    for name, (below, above) in RED_FLAGS.items():
        value = reading.get(name)
        if value is None or name in personal:
            continue
        if (below is not None and value < below) or (above is not None and value > above):
            out.append(name)
    return out
