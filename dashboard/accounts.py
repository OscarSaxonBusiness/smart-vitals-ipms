"""R5: clinician log-in. Passwords are never stored, only a salted PBKDF2 hash (UK GDPR: security of processing).

Make the hashes once with:  python -m dashboard.accounts
The demo accounts are simulated, like the patients. A real deployment would use the hospital's single sign-on.
"""
import hashlib
import hmac
import json
import os
from pathlib import Path

ACCOUNTS = Path(__file__).resolve().parents[1] / "data" / "clinicians.json"
ROUNDS = 200_000


def hash_password(password, salt=None):
    salt = salt or os.urandom(16).hex()
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), ROUNDS).hex()
    return {"salt": salt, "hash": digest}


def check_login(clinician_id, password, path=ACCOUNTS):
    """True only if the ID exists and the password matches. compare_digest stops timing attacks."""
    accounts = json.loads(Path(path).read_text())
    account = accounts.get(clinician_id.strip().upper())
    if not account:
        return False
    attempt = hash_password(password, account["salt"])["hash"]
    return hmac.compare_digest(attempt, account["hash"])


def display_name(clinician_id, path=ACCOUNTS):
    return json.loads(Path(path).read_text()).get(clinician_id, {}).get("name", clinician_id)


if __name__ == "__main__":
    demo = {"C01": ("Dr A. Patel", "demo-c01"), "C02": ("Dr B. Okafor", "demo-c02"),
            "C03": ("Nurse C. Hughes", "demo-c03"), "C04": ("Dr D. Novak", "demo-c04")}
    ACCOUNTS.write_text(json.dumps({cid: {"name": name, **hash_password(pw)} for cid, (name, pw) in demo.items()}, indent=1))
    print(f"Wrote {ACCOUNTS} (demo passwords are demo-c01 ... demo-c04)")
