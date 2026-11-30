"""Week 9 tests (the seams, per-patient limits and the dashboard), updated in Week 10: phones and clinicians log in first,
and the dashboard sends the clinician's token instead of a header. Run from the project folder:  pytest"""
import json
import math
from pathlib import Path

import pytest
import yaml

from app.limits import alert_level, breaches
from app.seams import schema_problems, to_mg_dl
from dashboard.app import create_app as create_dashboard, series

ROOT = Path(__file__).resolve().parents[1]
PATIENTS = json.loads((ROOT / "data" / "patients.json").read_text())
CALM = {"heart_rate": 72, "spo2": 97.0, "systolic_bp": 124, "diastolic_bp": 80, "temperature": 36.8, "glucose": None}
BOARD_SECRET = "test-dashboard-cookie-key-" + "y" * 16
from conftest import PASSWORDS        # noqa: E402  (the test accounts' passwords)


def reading(**changes):
    return {"reading_id": "T-001", "patient_id": "P004", "time": "2026-11-17T09:00:00", "app_version": "1.4", **CALM, **changes}


@pytest.fixture()
def api(make_api):
    return make_api()


def as_clinician(client, who):
    """Connect the dashboard straight to the API test client (a contract test between the two services), and log in."""
    def fetch(method, path, token, json=None):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        reply = client.open(path, method=method, json=json, headers=headers)
        return reply.status_code, reply.get_json()
    board = create_dashboard(fetch=fetch, secret=BOARD_SECRET)
    board.testing = True
    browser = board.test_client()
    assert browser.post("/login", data={"username": who, "password": PASSWORDS[who]}).status_code == 302, f"{who} could not log in"
    return browser


# ---- Task A: the seams (app/seams.py) and per-patient limits (app/limits.py) ----

def test_contract_catches_a_renamed_field():                                  # R2, R9 (class project 2a)
    assert schema_problems(reading()) == [], "an app 1.4 reading matches the contract"
    problems = schema_problems({**reading(), "SpO2": 91.0})
    assert len(problems) == 1 and "SpO2" in problems[0], f"'SpO2' is not in the contract: got {problems}"


def test_glucose_in_one_unit():                                               # R2 (class project 2b)
    assert to_mg_dl(7.2, "mmol/L") == 130 and to_mg_dl(3.0, "mmol/L") == 54, "1 mmol/L is about 18 mg/dL"
    assert to_mg_dl(130, "mg/dL") == 130 and to_mg_dl(None, "mmol/L") is None


def test_breaches_use_the_patients_own_limits():                              # R10 (class project 2c)
    assert breaches({"spo2": 83.0}, {"spo2": (85, 100)}) == ["spo2"]
    assert breaches({"spo2": 89.0}, {"spo2": (85, 100)}) == [] and breaches({"spo2": None}, {"spo2": (85, 100)}) == []


def test_page_review_or_nothing():                                            # R4, R10 (class project 2d)
    copd = {"spo2": (85, 100)}
    assert alert_level("Critical", {**CALM, "spo2": 83.0}, copd) == "page"
    assert alert_level("Warning", {**CALM, "heart_rate": 108}, {"heart_rate": (50, 100)}) == "page"
    assert alert_level("Critical", {**CALM, "spo2": 89.0}, copd) == "review"
    assert alert_level("Critical", {**CALM, "spo2": 89.0, "heart_rate": 130}, copd) == "page"
    assert alert_level("Normal", CALM, copd) == "none"


# ---- The API end to end ----

def test_app_2_reading_is_adapted_and_stored(api, login):                     # R2, R9: what goes in at the phone...
    v2 = {**reading(glucose=7.2, glucose_unit="mmol/L", app_version="2.0"), "patient_id": "P007", "SpO2": 91.5}
    del v2["spo2"]
    assert api.post("/readings", json=v2, headers=login(api, "P007")).status_code == 201, "an app 2.0 reading should be adapted, then stored"
    stored = api.get("/patients/P007/readings", headers=login(api, PATIENTS["P007"]["clinician"])).get_json()[0]
    assert stored["spo2"] == 91.5, "...must come out the same: SpO2 sent as 'SpO2' must be stored as spo2, not lost"
    assert stored["glucose"] == 130, "7.2 mmol/L must be stored as 130 mg/dL"


def test_an_unknown_field_is_rejected_by_name(api, login):                    # R9: fail loudly, and say why
    reply = api.post("/readings", json={**reading(), "Spo2": 95.0}, headers=login(api, "P004"))
    assert reply.status_code == 422 and any("Spo2" in p for p in reply.get_json()["problems"])


def test_only_the_patients_own_clinician_sets_limits(api, login):             # R5, R10
    other = next(c for c in ["C01", "C02", "C03", "C04"] if c != PATIENTS["P004"]["clinician"])
    reply = api.put("/patients/P004/thresholds", json={"limits": {"spo2": [85, 100]}, "reason": "COPD"}, headers=login(api, other))
    assert reply.status_code == 403


def test_limits_need_a_reason_and_a_possible_range(api, login):               # R10
    own = login(api, PATIENTS["P004"]["clinician"])
    assert api.put("/patients/P004/thresholds", json={"limits": {"spo2": [85, 100]}}, headers=own).status_code == 422
    assert api.put("/patients/P004/thresholds", json={"limits": {"spo2": [40, 100]}, "reason": "x"}, headers=own).status_code == 422


def test_own_limits_change_what_pages_and_are_audited(api, login):            # R10, R4
    who = PATIENTS["P004"]["clinician"]
    own = login(api, who)
    reply = api.put("/patients/P004/thresholds", json={"limits": {"spo2": [85, 100]}, "reason": "COPD, target 88-92%"}, headers=own)
    assert reply.status_code == 200
    assert api.post("/readings", json=reading(spo2=83.0), headers=login(api, "P004")).get_json()["level"] == "page", \
        "SpO2 83 breaks P004's own limit"
    changes = api.get("/patients/P004/thresholds", headers=own).get_json()["changes"]
    assert len(changes) == 1 and changes[0]["clinician_id"] == who and changes[0]["reason"], "who, what and why must be recorded"


# ---- The dashboard (dashboard/app.py) talks only to the API ----

def test_missing_values_become_gaps():                                        # R8: never join the dots across missing data
    values = series([{"spo2": 96.0}, {"spo2": None}, {"spo2": 95.0}], "spo2")
    assert values[0] == 96.0 and math.isnan(values[1]), "a missing value must become NaN (a gap), not 0 or the last value"


def test_dashboard_flags_a_patient_with_no_oxygen_data(api, login):           # R8, R9: silence is a signal
    phone = login(api, "P003")
    for minute in range(3):
        v2 = {**reading(reading_id=f"T-{minute}", time=f"2026-11-17T09:0{minute}:00"), "patient_id": "P003"}
        del v2["spo2"]                                                          # this phone never sends oxygen
        api.post("/readings", json=v2, headers=phone)
    who = PATIENTS["P003"]["clinician"]
    page = as_clinician(api, who).get(f"/clinician/{who}").get_data(as_text=True)
    assert "P003" in page and "No oxygen data" in page


def test_dashboard_form_sets_limits_through_the_api(api, login):              # R10 end to end: form -> dashboard -> API
    own = PATIENTS["P012"]["clinician"]
    board = as_clinician(api, own)
    board.post("/patient/P012/thresholds", data={"vital": "heart_rate", "low": "50", "high": "100", "reason": "after surgery"})
    assert api.get("/patients/P012/thresholds", headers=login(api, own)).get_json()["limits"] == {"heart_rate": [50, 100]}
    assert board.get("/chart/P012.png?vital=heart_rate").mimetype == "image/png"


def test_dashboard_says_when_the_api_is_down(monkeypatch):                    # R9: fail loudly, never show stale "Normal"
    import dashboard.app as board_module
    monkeypatch.setattr(board_module, "API_URL", "http://127.0.0.1:9")       # nothing listens here
    board = create_dashboard(secret=BOARD_SECRET)
    board.testing = True
    reply = board.test_client().get("/clinician/C01")
    assert reply.status_code == 503 and "cannot reach the API" in reply.get_data(as_text=True)


# ---- Three services ----

def test_compose_runs_three_services():
    for name in ["docker-compose.yml", "dashboard/Dockerfile", "dashboard/app.py", "app/seams.py", "app/limits.py"]:
        assert "___" not in (ROOT / name).read_text(), f"replace every ___ in {name}"
    services = yaml.safe_load((ROOT / "docker-compose.yml").read_text())["services"]
    board = services["dashboard"]
    assert board["environment"]["API_URL"] == "http://api:8000", "the dashboard reaches the API by its service name"
    assert "8080:8080" in board["ports"], "publish the dashboard on port 8080"
    assert board["depends_on"]["api"]["condition"] == "service_healthy", "start the dashboard once the API is healthy"
