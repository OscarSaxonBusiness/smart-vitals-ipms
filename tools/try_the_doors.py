"""Try the doors: Mallory's moves from the class project, against YOUR running API (Week 10).
Evidence for your threat model: each line says what was tried, what a locked door should answer, and what yours did.

    python -m tools.try_the_doors                 # API at http://localhost:8000 (python -m app.main, or docker compose up)

It reads .env, secrets/device_keys.json and secrets/demo_passwords.txt, so run it on your own machine, against your own
API only. It locks a made-up account ("nobody-...") for 15 minutes; no real account is locked.
The results are also written to docs/results/week10-doors.txt.
"""
import json
import os
import time
from pathlib import Path

import requests

from app.auth import b64, make_token, read_env_file, unb64

ROOT = Path(__file__).resolve().parents[1]
read_env_file(ROOT / ".env")
API_URL = os.environ.get("API_URL", "http://localhost:8000")


def call(method, path, token=None, headers=None, body=None):
    h = dict(headers or {})
    if token:
        h["Authorization"] = f"Bearer {token}"
    return requests.request(method, f"{API_URL}{path}", headers=h, json=body, timeout=10).status_code


def log_in(username, password):
    reply = requests.post(f"{API_URL}/login", json={"username": username, "password": password}, timeout=10)
    return reply.json().get("token") if reply.status_code == 200 else None


def main():
    keys = json.loads((ROOT / "secrets" / "device_keys.json").read_text())
    demo = {}
    for line in (ROOT / "secrets" / "demo_passwords.txt").read_text().splitlines()[1:]:      # "C01 (clinician): three-random-words"
        if ": " in line:
            demo[line.split(" (")[0]] = line.split(": ", 1)[1].strip()
    secret = os.environ["SECRET_KEY"].encode()
    c01, c02, a01 = log_in("C01", demo["C01"]), log_in("C02", demo["C02"]), log_in("A01", demo["A01"])
    phone = log_in("P003", keys["P003"])
    header, payload, signature = phone.split(".")
    claims = json.loads(unb64(payload))
    edited = f"{header}.{b64(json.dumps({**claims, 'sub': 'C01', 'role': 'clinician'}).encode())}.{signature}"
    now = int(time.time())
    expired = make_token({"sub": "C01", "role": "clinician", "iat": now - 3600, "exp": now - 60}, secret)
    forged = make_token({"sub": "C01", "role": "clinician", "iat": now, "exp": now + 900}, b"not-the-api-secret" * 2)
    # the start of the simulated day, so a test reading never becomes the dashboard's "newest reading" clock (silence alarm)
    reading = lambda rid, pid: {"reading_id": rid, "patient_id": pid, "time": "2026-11-17T09:00:00", "heart_rate": 74,
                                "spo2": 97.0, "systolic_bp": 120, "diastolic_bp": 78, "temperature": 36.8, "glucose": None}
    nobody = f"nobody-{now}"                                   # a made-up account, new each run
    wrong = [call("POST", "/login", body={"username": nobody, "password": f"guess{i}"}) for i in range(6)]
    tries = [
        ("S", "Read P004's history with no token", 401, call("GET", "/patients/P004/readings")),
        ("S", "Read P004 with only the Week 9 header X-Clinician-ID: C01", 401,
         call("GET", "/patients/P004/readings", headers={"X-Clinician-ID": "C01"})),
        ("S", "Send a reading with no token", 401, call("POST", "/readings", body=reading("DOORS-001", "P012"))),
        ("S", "Log in with a wrong password", 401, wrong[0]),
        ("D", "6th wrong password in a row for one account", 429, wrong[5]),
        ("T", "Edit a phone's token to say 'clinician C01'", 401, call("GET", "/patients/P004/readings", token=edited)),
        ("S", "A token signed with a different secret", 401, call("GET", "/patients/P004/readings", token=forged)),
        ("S", "A correctly signed token that has run out", 401, call("GET", "/patients/P004/readings", token=expired)),
        ("T", "P003's phone sends a reading for P012", 403, call("POST", "/readings", token=phone, body=reading("DOORS-002", "P012"))),
        ("I", "Clinician C02 reads C01's patient P004", 403, call("GET", "/patients/P004/readings", token=c02)),
        ("I", "C02 lists C01's alerts", 403, call("GET", "/alerts?clinician=C01", token=c02)),
        ("E", "C02 changes P004's limits", 403, call("PUT", "/patients/P004/thresholds", token=c02,
                                                     body={"limits": {"spo2": [80, 100]}, "reason": "test"})),
        ("E", "Admin A01 reads P004's vitals (least privilege)", 403, call("GET", "/patients/P004/readings", token=a01)),
        ("E", "Phone P003 reads the access log", 403, call("GET", "/access-log", token=phone)),
        ("R", "Admin A01 reads the access log", 200, call("GET", "/access-log", token=a01)),
        ("-", "C01 reads own patient P004 (must still work)", 200, call("GET", "/patients/P004/readings", token=c01)),
        ("-", "P003's phone sends its own reading (must still work)", (200, 201),
         call("POST", "/readings", token=phone, body=reading("DOORS-003", "P003"))),
    ]
    lines = [f"Try the doors: {API_URL}  ({time.strftime('%d %b %Y %H:%M')})", "",
             f"{'':3}{'STRIDE':<7}{'What was tried':<62}{'Expect':<8}{'Got':<5}"]
    for letter, what, expect, got in tries:
        ok = got in (expect if isinstance(expect, tuple) else (expect,))
        shown = "/".join(map(str, expect)) if isinstance(expect, tuple) else str(expect)
        lines.append(f"{'ok ' if ok else 'XX '}{letter:<7}{what:<62}{shown:<8}{got:<5}")
    passed = sum(l.startswith("ok") for l in lines)
    lines += ["", f"{passed} of {len(tries)} doors behave as they should." + ("" if passed == len(tries) else "  XX = look at this one.")]
    print("\n".join(lines))
    out = ROOT / "docs" / "results" / "week10-doors.txt"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n")
    print(f"\nWritten to {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
