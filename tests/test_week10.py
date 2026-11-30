"""Week 10 tests: log-in, tokens, roles, lockout, the access log, secrets and the model fingerprint (requirement 5).
Run from the project folder:  pytest      NameError: name '___' means a blank is left in app/auth.py."""
import hashlib
import json
import shutil
import time
from pathlib import Path

import pytest
import yaml

from app.auth import b64, can_access, hash_password, make_token, read_token, unb64, verify_password
from app.main import create_app
from conftest import PASSWORDS, SECRET           # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PATIENTS = json.loads((ROOT / "data" / "patients.json").read_text())
CALM = {"reading_id": "W10-001", "patient_id": "P004", "time": "2026-11-24T09:00:00", "heart_rate": 72, "spo2": 91.0,
        "systolic_bp": 124, "diastolic_bp": 80, "temperature": 36.8, "glucose": None}


@pytest.fixture()
def api(make_api):
    return make_api()


# ---- Task A: app/auth.py (class project, Step 2) ----

def test_password_fingerprints_are_salted_and_slow():                          # class project 2a
    a, b = bytes(16), bytes([1] * 16)
    assert hash_password("Password1", a) != hash_password("Password1", b), "different salts must give different fingerprints"
    assert hash_password("Password1", a) == hashlib.pbkdf2_hmac("sha256", b"Password1", a, 600_000), \
        "use PBKDF2-HMAC-SHA256 with the salt and 600,000 rounds (ROUNDS)"


def test_verify_password():                                                    # class project 2a
    stored = hash_password("harbour-violet-kettle", bytes(16))
    assert verify_password("harbour-violet-kettle", bytes(16), stored) is True
    assert verify_password("Harbour-violet-kettle", bytes(16), stored) is False


def test_tokens_are_checked():                                                 # class project 2b
    now = int(time.time())
    token = make_token({"sub": "C01", "role": "clinician", "iat": now, "exp": now + 900}, SECRET.encode())
    assert read_token(token, SECRET.encode(), now)["sub"] == "C01", "a genuine, in-date token gives its claims"
    h, p, s = token.split(".")
    edited = f"{h}.{b64(json.dumps({**json.loads(unb64(p)), 'role': 'admin'}).encode())}.{s}"
    assert read_token(edited, SECRET.encode(), now) is None, "an edited payload must be refused"
    assert read_token(token, b"another-secret-entirely-xxxxxxxxxxxx", now) is None, "a different secret must be refused"
    assert read_token(token, SECRET.encode(), now + 900) is None, "at exp (and after) the token has run out"
    assert read_token("not-a-token", SECRET.encode(), now) is None


def test_who_may_do_what():                                                    # class project 2c
    own = PATIENTS["P004"]["clinician"]
    other = next(c for c in ["C01", "C02", "C03", "C04"] if c != own)
    assert can_access({"sub": own, "role": "clinician"}, "read", "P004", PATIENTS) is True
    assert can_access({"sub": own, "role": "clinician"}, "change limits", "P004", PATIENTS) is True
    assert can_access({"sub": other, "role": "clinician"}, "read", "P004", PATIENTS) is False
    assert can_access({"sub": "P003", "role": "device"}, "send", "P003", PATIENTS) is True
    assert can_access({"sub": "P003", "role": "device"}, "send", "P004", PATIENTS) is False
    assert can_access({"sub": "P003", "role": "device"}, "read", "P003", PATIENTS) is False
    assert can_access({"sub": "A01", "role": "admin"}, "read", "P004", PATIENTS) is False, "least privilege: no vitals for admins"
    assert can_access(None, "read", "P004", PATIENTS) is False


# ---- Task A: the API's doors ----

def test_no_token_no_entry(api):                                               # R5: spoofing
    reply = api.get("/patients/P004/readings")
    assert reply.status_code == 401 and reply.headers.get("WWW-Authenticate") == "Bearer"
    assert api.get("/patients/P004/readings", headers={"X-Clinician-ID": "C01"}).status_code == 401, \
        "the Week 9 header is not proof of anything: identity comes only from a token"
    assert api.post("/readings", json=CALM).status_code == 401, "nobody may send readings without a phone's token"


def test_log_in(api):
    reply = api.post("/login", json={"username": "C01", "password": PASSWORDS["C01"]})
    assert reply.status_code == 200 and reply.get_json()["role"] == "clinician"
    token = reply.get_json()["token"]
    assert api.get("/me", headers={"Authorization": f"Bearer {token}"}).get_json()["sub"] == "C01"
    wrong = api.post("/login", json={"username": "C01", "password": "Password1"})
    nobody = api.post("/login", json={"username": "C99", "password": "x"})
    assert wrong.status_code == nobody.status_code == 401 and wrong.get_json() == nobody.get_json(), \
        "a wrong password and an unknown username must get the same answer (do not tell an attacker which one exists)"


def test_clinician_tokens_run_out(make_api, login):                           # R5: a copied token does not work for ever
    now = [time.time()]
    api = make_api(clock=lambda: now[0])
    headers = login(api, "C01")
    assert api.get("/patients?clinician=C01", headers=headers).status_code == 200
    now[0] += 16 * 60
    assert api.get("/patients?clinician=C01", headers=headers).status_code == 401, "TOKEN_MINUTES is 15: after 16 minutes, 401"


def test_phones_send_only_for_their_own_patient(api, login):                  # R5, R2: tampering
    assert api.post("/readings", json=CALM, headers=login(api, "P004")).status_code == 201
    claimed = {**CALM, "reading_id": "P012-025", "patient_id": "P012"}
    assert api.post("/readings", json=claimed, headers=login(api, "P003")).status_code == 403, \
        "P003's phone must not be able to send (or claim the IDs of) P012's readings"
    assert api.get("/patients/P004/readings", headers=login(api, "P004")).status_code == 403, "a phone reads nothing"


def test_admin_reads_the_access_log_but_no_vitals(api, login):                 # least privilege; repudiation
    admin = login(api, "A01")
    assert api.get("/patients/P004/readings", headers=admin).status_code == 403
    assert api.get("/access-log", headers=admin).status_code == 200
    assert api.get("/access-log", headers=login(api, "C01")).status_code == 403, "clinicians do not read the security log"


def test_refusals_are_logged(api, login):                                      # R5: repudiation
    other = next(c for c in ["C01", "C02", "C03", "C04"] if c != PATIENTS["P004"]["clinician"])
    api.get("/patients/P004/readings", headers=login(api, other))
    log = api.get("/access-log", headers=login(api, "A01")).get_json()
    assert any(r["who"] == other and r["target"] == "P004" and r["outcome"].startswith("403") for r in log), \
        "a refused look-up must be in the access log: who, what, when"


def test_lockout_after_five_wrong_passwords(api):                              # R5: guessing (and its cost)
    codes = [api.post("/login", json={"username": "C03", "password": f"guess{i}"}).status_code for i in range(5)]
    assert codes == [401] * 5
    right = api.post("/login", json={"username": "C03", "password": PASSWORDS["C03"]})
    assert right.status_code == 429 and right.headers.get("Retry-After"), \
        "after 5 wrong passwords even the right one waits (429, with Retry-After)"


def test_audit_takes_who_from_the_token(api, login):                           # R10 + R5
    own = PATIENTS["P004"]["clinician"]
    reply = api.put("/patients/P004/thresholds", json={"limits": {"spo2": [85, 100]}, "reason": "COPD"},
                    headers={**login(api, own), "X-Clinician-ID": "C04"})            # a header cannot change who you are
    assert reply.status_code == 200
    changes = api.get("/patients/P004/thresholds", headers=login(api, own)).get_json()["changes"]
    assert changes[-1]["clinician_id"] == own


def test_api_needs_a_real_secret_key(tmp_path, accounts_file):                 # secrets live outside the code
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app(db_path=tmp_path / "x.db", users_path=accounts_file, secret_key="short")


def test_api_refuses_a_swapped_model(tmp_path, accounts_file):                 # tampering with the model file
    models = tmp_path / "models"
    models.mkdir()
    shutil.copy(ROOT / "models" / "first_model.joblib", models / "first_model.joblib")
    card = json.loads((ROOT / "models" / "first_model.json").read_text())
    assert card.get("sha256"), "record your model's fingerprint first:  python -m tools.fingerprint_model"
    (models / "first_model.json").write_text(json.dumps(card))
    create_app(model_path=models / "first_model.joblib", db_path=tmp_path / "x.db", users_path=accounts_file, secret_key=SECRET)
    with open(models / "first_model.joblib", "ab") as f:
        f.write(b"one more byte")                                                  # the file is no longer the model we tested
    with pytest.raises(RuntimeError, match="fingerprint"):
        create_app(model_path=models / "first_model.joblib", db_path=tmp_path / "y.db", users_path=accounts_file, secret_key=SECRET)


# ---- Task B: secrets stay out of Git, images and compose ----

def test_secrets_stay_out_of_git_and_images():
    assert {".env", "secrets/"} <= set((ROOT / ".gitignore").read_text().split()), ".gitignore must list .env and secrets/"
    assert {".env", "secrets"} <= set((ROOT / ".dockerignore").read_text().split()), ".dockerignore must list .env and secrets"
    compose = (ROOT / "docker-compose.yml").read_text()
    services = yaml.safe_load(compose)["services"]
    assert services["api"]["environment"]["SECRET_KEY"].startswith("${SECRET_KEY"), "the key comes from .env, never typed into compose"
    assert "users" in services["api"].get("secrets", []), "the API reads the accounts file as a compose secret"
    assert "device_keys" in services["simulator"].get("secrets", []), "the phones' keys reach only the simulator"
    assert "users" not in services["simulator"].get("secrets", []) and "secrets" not in services["dashboard"], \
        "least privilege: each service gets only the secrets it needs"


def test_dashboard_needs_a_log_in(api):                                         # Task B: no more ?as=
    from dashboard.app import create_app as create_dashboard

    def fetch(method, path, token, json=None):
        reply = api.open(path, method=method, json=json, headers={"Authorization": f"Bearer {token}"} if token else {})
        return reply.status_code, reply.get_json()
    browser = create_dashboard(fetch=fetch, secret="test-dashboard-cookie-key-" + "y" * 16).test_client()
    assert browser.get("/clinician/C01").status_code == 302, "not logged in: send the clinician to the log-in page"
    assert browser.post("/login", data={"username": "C01", "password": "wrong"}).status_code == 401
    assert browser.post("/login", data={"username": "C01", "password": PASSWORDS["C01"]}).status_code == 302
    page = browser.get("/clinician/C01").get_data(as_text=True)
    assert "Logged in as" in page and "?as=" not in page
    assert browser.get("/patient/P001").status_code == 403, "C01 may not open another clinician's patient"
    browser.get("/logout")
    assert browser.get("/clinician/C01").status_code == 302, "after logging out, the pages are closed again"
