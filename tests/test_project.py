"""My own tests, added on top of the course's Week 8-10 tests: risk groups (R1) from conditions, age and history."""
import json
from pathlib import Path

from app.risk import risk_group, risk_points

ROOT = Path(__file__).resolve().parents[1]
PATIENTS = json.loads((ROOT / "data" / "patients.json").read_text())
CRITICAL = dict(heart_rate=135, spo2=82.0, systolic_bp=85, diastolic_bp=55, temperature=39.6)


def reading(n, pid, **vitals):
    base = {"reading_id": f"{pid}-T{n:02}", "patient_id": pid, "time": f"2026-11-17T09:{n:02}:00", "heart_rate": 75,
            "spo2": 97.0, "systolic_bp": 120, "diastolic_bp": 78, "temperature": 36.8, "glucose": None}
    return {**base, **vitals}


def test_risk_groups_from_conditions_and_age():                                   # R1
    assert risk_group({"age": 40, "conditions": []}) == "Low"
    assert risk_group({"age": 60, "conditions": ["copd"]}) == "Medium"
    assert risk_group({"age": 80, "conditions": ["heart failure"]}) == "High"      # 3 + 1 for age


def test_page_history_raises_risk():                                               # R1: "and history"
    patient = {"age": 50, "conditions": ["high blood pressure"]}                    # 1 point: Low
    assert risk_group(patient, recent_pages=2) == "Low"
    assert risk_points(patient, recent_pages=3) == 3 and risk_group(patient, recent_pages=3) == "Medium"


def test_every_patient_group_matches_the_models_risk_level():                      # the model's input agrees with R1
    level = {1: "Low", 2: "Medium", 3: "High"}
    wrong = [pid for pid, p in PATIENTS.items() if risk_group(p) != level[p["risk_level"]]]
    assert not wrong, f"risk group and the model's risk_level disagree for {wrong}"


def test_patient_list_shows_risk_group_and_history_moves_it(make_api, login):     # R1 through the API, with log-in
    api = make_api()
    phone = login(api, "P002")                                                     # P002 starts Low (diabetes only)
    for n in range(1, 4):
        assert api.post("/readings", json=reading(n, "P002", **CRITICAL), headers=phone).status_code == 201
    who = PATIENTS["P002"]["clinician"]
    listed = api.get(f"/patients?clinician={who}", headers=login(api, who)).get_json()
    p002 = next(p for p in listed if p["patient_id"] == "P002")
    assert p002["pages"] == 3 and p002["risk_group"] == "Medium", p002
    assert all({"risk_group", "risk_points", "conditions", "age"} <= set(p) for p in listed)


def test_risk_list_is_only_for_the_own_clinician(make_api, login):               # R5 still holds for the new fields
    api = make_api()
    other = next(c for c in ["C01", "C02", "C03", "C04"] if c != PATIENTS["P002"]["clinician"])
    reply = api.get(f"/patients?clinician={PATIENTS['P002']['clinician']}", headers=login(api, other))
    assert reply.status_code == 403


def test_safety_net_pages_a_single_vital_emergency(make_api, login):               # R3/R4: the first model's blind spot
    api = make_api(model_path=ROOT / "models" / "first_model.joblib")              # the model that had the blind spot
    phone = login(api, "P002")
    reply = api.post("/readings", json=reading(1, "P002", glucose=45), headers=phone).get_json()   # a hypo, all else normal
    assert reply["level"] == "page", f"glucose 45 must page even if the model says {reply['status']}"
    who = PATIENTS["P002"]["clinician"]
    alerts = api.get(f"/alerts?clinician={who}", headers=login(api, who)).get_json()
    assert alerts and "safety net" in alerts[-1]["reason"]


def test_safety_net_respects_a_personal_range(make_api, login):                    # never overrides the clinician
    api = make_api()
    own = PATIENTS["P004"]["clinician"]
    api.put("/patients/P004/thresholds", json={"limits": {"spo2": [85, 100]}, "reason": "COPD, target 88-92%"},
            headers=login(api, own))
    reply = api.post("/readings", json=reading(1, "P004", spo2=89.0), headers=login(api, "P004")).get_json()
    assert reply["level"] != "page", "SpO2 89 is inside P004's own range: the safety net must not page"


def test_no_alert_for_a_normal_reading(make_api, login):
    api = make_api()
    assert api.post("/readings", json=reading(1, "P002"), headers=login(api, "P002")).get_json()["level"] == "none"


def test_improved_model_has_no_single_vital_blind_spots():                       # ADR 7: augmentation + threshold
    import warnings
    from tools.probe_model import probe
    from app.main import load_checked_model
    warnings.filterwarnings("ignore", message="X does not have valid feature names")
    model, info = load_checked_model(ROOT / "models" / "improved_model.joblib")
    assert probe(model, info["features"]) == 0


def test_improved_model_pages_a_hypo_by_itself(make_api, login):                  # the model, not only the safety net
    api = make_api()
    reply = api.post("/readings", json=reading(1, "P002", glucose=45), headers=login(api, "P002")).get_json()
    assert reply["status"] == "Critical" and reply["level"] == "page"


def test_a_page_says_why(make_api, login):                                       # why this alert? (app/explain.py)
    api = make_api()
    reply = api.post("/readings", json=reading(1, "P002", spo2=84.0), headers=login(api, "P002")).get_json()
    assert reply["level"] == "page" and "because of" in reply["reason"] and "spo2" in reply["reason"], reply["reason"]


def test_unusual_reading_becomes_a_review_not_a_page(make_api, login):           # unsupervised anomaly detector (ADR 8)
    api = make_api()
    odd = dict(heart_rate=45, spo2=95.0, systolic_bp=100, diastolic_bp=55, temperature=35.6)   # Warning for the model
    reply = api.post("/readings", json=reading(1, "P002", **odd), headers=login(api, "P002")).get_json()
    assert reply["unusual"] and reply["level"] == "review", reply
    assert "anomaly detector" in reply["reason"] and "because of" in reply["reason"]


def test_anomaly_detector_can_be_switched_off(make_api, login, monkeypatch):
    monkeypatch.setenv("ANOMALY", "off")
    api = make_api()
    odd = dict(heart_rate=45, spo2=95.0, systolic_bp=100, diastolic_bp=55, temperature=35.6)
    reply = api.post("/readings", json=reading(1, "P002", **odd), headers=login(api, "P002")).get_json()
    assert reply["level"] == "none" and not reply["unusual"]


def test_silence_alarm_flags_a_quiet_patient(make_api, login):                   # R9: silence is a signal
    api = make_api()
    for n in range(1, 4):                                                          # P016 sends 09:01-09:03, then stops
        api.post("/readings", json=reading(n, "P016"), headers=login(api, "P016"))
    for n in range(1, 16):                                                         # P004 keeps sending until 09:15
        api.post("/readings", json=reading(n, "P004"), headers=login(api, "P004"))
    for n in range(1, 16):                                                         # P020's oximeter stops after 09:02
        api.post("/readings", json=reading(n, "P020", **({"spo2": None} if n > 2 else {})), headers=login(api, "P020"))
    who = PATIENTS["P016"]["clinician"]
    listed = {p["patient_id"]: p for p in api.get(f"/patients?clinician={who}", headers=login(api, who)).get_json()}
    assert listed["P016"]["silent"] and listed["P016"]["silent_minutes"] == 12
    assert not listed["P004"]["silent"]
    assert listed["P020"]["silent"] and listed["P020"]["spo2_silent_minutes"] == 13
    assert listed["P008"]["silent"] and listed["P008"]["silent_minutes"] is None    # never sent anything
