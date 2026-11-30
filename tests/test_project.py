"""My own tests, added on top of the course's Week 8-10 tests: risk groups (R1) from conditions, age and history."""
import json
from pathlib import Path

from app.risk import risk_group, risk_points

PATIENTS = json.loads((Path(__file__).resolve().parents[1] / "data" / "patients.json").read_text())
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


def test_safety_net_pages_a_single_vital_emergency(make_api, login):               # R3/R4: the model's blind spot
    api = make_api()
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
