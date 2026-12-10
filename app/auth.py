"""Log-in, tokens and who may do what (requirement 5). Week 10.

Finish the four functions marked TODO with your class-project answers (Step 2): hash_password, verify_password,
read_token and can_access. Everything else in this file is ready to use: read it.

* Passwords are never stored. Only a salted, slow fingerprint is kept: PBKDF2-HMAC-SHA256 with 600,000 rounds
  (OWASP Password Storage Cheat Sheet).
* Tokens are JSON Web Tokens (RFC 7519) signed with HMAC-SHA256 ("HS256"). Anyone can READ a token;
  only someone who knows SECRET_KEY can MAKE one. That is why SECRET_KEY must never be in the code or in Git.
"""
import base64
import hashlib
import hmac
import json
import os
from pathlib import Path

ROUNDS = 600_000          # OWASP's minimum for PBKDF2-HMAC-SHA256


# ---- 1. Passwords (class project, Step 2a) ----

def hash_password(password, salt):
    """A SLOW, SALTED fingerprint of a password. Store this and the salt, never the password."""
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ROUNDS)


def verify_password(password, salt, stored):
    """True if this password gives the stored fingerprint. compare_digest takes the same time whether or not they match."""
    return hmac.compare_digest(hash_password(password, salt), stored)


# ---- 2. Tokens (class project, Step 2b) ----

def b64(data):
    """bytes -> URL-safe text, without '=' padding (as JWTs do)."""
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def unb64(text):
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def sign(text, secret):
    """An HMAC-SHA256 signature: only someone who knows the secret can make it."""
    return b64(hmac.new(secret, text.encode(), hashlib.sha256).digest())


def make_token(claims, secret):
    """header.payload.signature. The payload is READABLE by anyone: never put a secret or patient data in it."""
    header = b64(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    payload = b64(json.dumps(claims).encode())
    return f"{header}.{payload}.{sign(header + '.' + payload, secret)}"


def read_token(token, secret, now):
    """The claims inside a token, or None if it is forged, edited or out of date."""
    parts = token.split(".")
    if len(parts) != 3:                                      # not header.payload.signature
        return None
    header, payload, signature = parts
    expected = sign(header + "." + payload, secret)             # sign it again, with OUR secret
    if not hmac.compare_digest(signature, expected):         # a different signature: forged or edited
        return None
    try:
        claims = json.loads(unb64(payload))
    except ValueError:                                       # not JSON: not one of ours
        return None
    if claims.get("exp", 0) <= now:                          # has it run out?
        return None
    return claims


# ---- 3. Who may do what (class project, Step 2c) ----

def can_access(claims, action, patient_id, patients):
    """May the holder of these claims do this action to this patient's data?
    action: 'read' or 'change limits' (clinicians), 'send' (a patient's phone). patients: the register (data/patients.json)."""
    if claims is None or patient_id not in patients:         # no valid token, or no such patient
        return False
    if claims.get("role") == "clinician":                    # clinicians read, and set limits for, their OWN patients
        return action in ("read", "change limits") and patients[patient_id]["clinician"] == claims["sub"]
    if claims.get("role") == "device":                       # a phone SENDS readings for its OWN patient only
        return action == "send" and patient_id == claims["sub"]
    return False                                             # admins and anyone else: no patient data (least privilege)


# ---- 4. Ready to use: accounts, lockout, settings ----

def new_account(password, role):
    """One entry for secrets/users.json: the role, a random salt and the fingerprint. Never the password."""
    salt = os.urandom(16)
    return {"role": role, "salt": salt.hex(), "hash": hash_password(password, salt).hex()}


def load_accounts(path):
    """secrets/users.json -> {username: {"role", "salt", "hash"}}, with salt and hash as bytes."""
    data = json.loads(Path(path).read_text())
    return {name: {"role": a["role"], "salt": bytes.fromhex(a["salt"]), "hash": bytes.fromhex(a["hash"])} for name, a in data.items()}


class LoginGuard:
    """5 wrong passwords for one account within 15 minutes locks that account for 15 minutes.
    It slows down guessing, but anyone who knows a username can lock its owner out: see the class project, Step 4b."""

    def __init__(self, limit=5, window=900):
        self.limit, self.window, self.failures, self.until = limit, window, {}, {}

    def locked_for(self, username, now):
        """Seconds until this account may try again (0 = not locked)."""
        return max(0, int(self.until.get(username, 0) - now))

    def failed(self, username, now):
        recent = [t for t in self.failures.get(username, []) if t > now - self.window] + [now]
        self.failures[username] = recent
        if len(recent) >= self.limit:
            self.until[username] = now + self.window

    def succeeded(self, username):
        self.failures.pop(username, None)


def read_env_file(path):
    """Copy KEY=value lines from a .env file into the environment (for running on your own machine).
    Values already set in the environment win. Inside a container there is no .env: compose passes the values."""
    path = Path(path)
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())
