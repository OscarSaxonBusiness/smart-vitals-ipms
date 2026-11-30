"""Tests for the parts I added after Milestone 1: risk groups (R1), thresholds (R10), patient list (R5)."""
import json
from pathlib import Path

import pytest

from app.main import create_app
from app.risk import risk_group, risk_points
from app.thresholds import breaches, clean

PATIENTS = json.loads((Path(__file__).resolve().parents[1] / "data" / "patients.json").read_text())
CRITICAL = dict(heart_rate=135, spo2=82.0, systolic_bp=85, diastolic_bp=55, temperature=39.6)


@pytest.fixture()
def client(tmp_path):
    app = create_app(db_path=tmp_path / "test.db")
    app.testing = True
    return app.test_client()


def reading(n=1, **changes):
    base = {"reading_id": f"T-{n:03}", "patient_id": "P001", "time": f"2026-11-10T09:{n:02}:00", "heart_rate": 75,
            "spo2": 97.0, "systolic_bp": 120, "diastolic_bp": 78, "temperature": 36.8, "glucose": None}
    return {**base, **changes}


# ---- R1: risk groups -------------------------------------------------------------------------------
def test_risk_groups_from_conditions_and_age():
    assert risk_group({"age": 40, "conditions": []}) == "Low"
    assert risk_group({"age": 60, "conditions": ["copd"]}) == "Medium"
    assert risk_group({"age": 80, "conditions": ["heart failure"]}) == "High"          # 3 + 1 for age


def test_alert_history_raises_risk():
    patient = {"age": 50, "conditions": ["high blood pressure"]}                        # 1 point: Low
    assert risk_group(patient, recent_alerts=0) == "Low"
    assert risk_points(patient, recent_alerts=3) == 3 and risk_group(patient, recent_alerts=3) == "Medium"


def test_every_patient_group_matches_the_models_risk_level():
    level = {1: "Low", 2: "Medium", 3: "High"}
    wrong = [pid for pid, p in PATIENTS.items() if risk_group(p) != level[p["risk_level"]]]
    assert not wrong, f"risk group and the model's risk_level disagree for {wrong}"


# ---- R10: thresholds -------------------------------------------------------------------------------
def test_threshold_checks():
    assert clean({"spo2": [88, 100]}) == ({"spo2": [88.0, 100.0]}, [])
    assert clean({"spo2": [100, 88]})[1], "low above high must be refused"
    assert clean({"shoe_size": [1, 2]})[1], "unknown vitals must be refused"
    assert breaches({"spo2": 87}, {"spo2": [88, 100]}) and not breaches({"spo2": 95}, {"spo2": [88, 100]})


def test_clinician_threshold_raises_alert(client):
    clinician = PATIENTS["P001"]["clinician"]
    assert client.put("/patients/P001/thresholds", json={"heart_rate": [50, 70]}).status_code == 200
    reply = client.post("/readings", json=reading(1, heart_rate=75)).get_json()      # Normal for the model, but above 70
    assert reply["alert"], "a reading outside the clinician's threshold should raise an alert"
    alerts = client.get("/alerts", query_string={"clinician": clinician}).get_json()
    assert alerts[0]["status"] == "Threshold" and "heart_rate" in alerts[0]["reason"]


def test_bad_threshold_is_rejected(client):
    assert client.put("/patients/P001/thresholds", json={"spo2": [100, 80]}).status_code == 422
    assert client.put("/patients/P999/thresholds", json={"spo2": [80, 100]}).status_code == 404


def test_no_threshold_alert_without_thresholds(client):
    assert not client.post("/readings", json=reading(1)).get_json()["alert"]


# ---- R5 + R1: patient list -------------------------------------------------------------------------
def test_patient_list_shows_only_own_patients(tmp_path, monkeypatch):
    monkeypatch.setenv("CHECK_ACCESS", "on")
    app = create_app(db_path=tmp_path / "access.db")
    client = app.test_client()
    own = PATIENTS["P001"]["clinician"]
    other = next(c for c in ["C01", "C02", "C03", "C04"] if c != own)
    listed = client.get("/patients", query_string={"clinician": own}, headers={"X-Clinician-ID": own}).get_json()
    assert {p["patient_id"] for p in listed} == {pid for pid, p in PATIENTS.items() if p["clinician"] == own}
    assert all("risk_group" in p for p in listed)
    assert client.get("/patients", query_string={"clinician": own}, headers={"X-Clinician-ID": other}).status_code == 403
    assert client.put("/patients/P001/thresholds", json={"spo2": [88, 100]},
                      headers={"X-Clinician-ID": other}).status_code == 403, "only the own clinician may set thresholds"


def test_critical_alerts_count_towards_risk(client):
    clinician = PATIENTS["P002"]["clinician"]                                         # P002 starts Low (diabetes only)
    for n in range(1, 4):
        client.post("/readings", json=reading(n, patient_id="P002", **CRITICAL))
    p002 = next(p for p in client.get("/patients", query_string={"clinician": clinician}).get_json()
                if p["patient_id"] == "P002")
    assert p002["critical_alerts"] == 3 and p002["risk_group"] == "Medium"
