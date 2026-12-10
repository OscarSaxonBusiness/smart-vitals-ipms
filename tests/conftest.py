"""Shared test fixtures (Week 10). Since Week 10 the API needs a log-in, so every test logs in first.
The test accounts are made with YOUR hash_password from app/auth.py: if it still has a ___, every API test says so."""
import json
from pathlib import Path

import pytest

from app.auth import new_account

ROOT = Path(__file__).resolve().parents[1]
PATIENTS = json.loads((ROOT / "data" / "patients.json").read_text())
SECRET = "test-signing-key-for-pytest-only-" + "x" * 16       # never use a key like this outside tests
PASSWORDS = {"C01": "test-c01", "C02": "test-c02", "C03": "test-c03", "C04": "test-c04", "A01": "test-admin"}


def phone_key(pid):
    return f"test-phone-{pid}"


@pytest.fixture(scope="session")
def accounts_file(tmp_path_factory):
    """Test accounts: 4 clinicians, 1 admin, a phone for every patient. 25 slow fingerprints: a few seconds, once."""
    accounts = {who: new_account(pw, "admin" if who == "A01" else "clinician") for who, pw in PASSWORDS.items()}
    accounts.update({pid: new_account(phone_key(pid), "device") for pid in PATIENTS})
    path = tmp_path_factory.mktemp("secrets") / "users.json"
    path.write_text(json.dumps(accounts))
    return path


@pytest.fixture()
def make_api(tmp_path, accounts_file):
    """make_api() gives a fresh API (empty database, test accounts, test key) as a Flask test client."""
    def make(**settings):
        from app.main import create_app
        app = create_app(db_path=tmp_path / "test.db", users_path=accounts_file, secret_key=SECRET, **settings)
        app.testing = True
        return app.test_client()
    return make


@pytest.fixture()
def login():
    """login(client, "C01") or login(client, "P003"): log in, and get the headers to send with each request."""
    def log_in(client, who):
        password = PASSWORDS.get(who) or phone_key(who)
        reply = client.post("/login", json={"username": who, "password": password})
        assert reply.status_code == 200, f"{who} could not log in: {reply.status_code} {reply.get_json()}"
        return {"Authorization": "Bearer " + reply.get_json()["token"]}
    return log_in
