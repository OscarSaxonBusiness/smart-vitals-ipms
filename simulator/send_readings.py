"""Smart Vitals simulator (requirement 2): sends readings to the API, the way patients' phones would. Week 10 version:
each phone logs in with its own key and sends a token with every reading.

Run it on your own computer, with the API running:   python -m simulator.send_readings
In a container, API_URL points at the api service instead of localhost (see docker-compose.yml).

Settings (environment variables):
  API_URL      where the API is                                  (default: http://localhost:8000)
  MINUTES      how many minutes to simulate                      (default: 30)
  FAULTS       "on" adds dropouts, glitches, late readings and resent copies (default: on)
  APP_V2       "on": five phones run app 2.0 ('SpO2' renamed, glucose in mmol/L) (default: on)
  SEED_LIMITS  "on": first, clinician C01 logs in and sets P004's and P012's own alert limits (default: on)
  SEED_PASSWORD     C01's password, for SEED_LIMITS (on your own machine it comes from .env)
  DEVICE_KEYS_PATH  the phones' keys (default: secrets/device_keys.json; in compose, a secret)
  SPEED        seconds to wait between readings; 0 = as fast as possible (default: 0)
  OUTAGE       my addition: "P016@18" = P016's phone stops sending from minute 18 (a flat battery), to show the
               silence alarm; "P016@10-20" = only from minute 10 to 20 (default: off)
"""
import json
import os
import random
import time
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import requests

API_URL = os.environ.get("API_URL", "http://localhost:8000")
MINUTES = int(os.environ.get("MINUTES", 30))
FAULTS = os.environ.get("FAULTS", "on") == "on"
APP_V2 = os.environ.get("APP_V2", "on") == "on"
SEED_LIMITS = os.environ.get("SEED_LIMITS", "on") == "on"
SPEED = float(os.environ.get("SPEED", 0))
OUTAGE = os.environ.get("OUTAGE", "")
ROOT = Path(__file__).resolve().parents[1]
for line in (ROOT / ".env").read_text().splitlines() if (ROOT / ".env").exists() else []:      # running on your own machine
    if "=" in line and not line.lstrip().startswith("#"):
        os.environ.setdefault(line.split("=", 1)[0].strip(), line.split("=", 1)[1].strip())
PATIENTS = json.loads((ROOT / "data" / "patients.json").read_text())
DEVICE_KEYS_PATH = Path(os.environ.get("DEVICE_KEYS_PATH", ROOT / "secrets" / "device_keys.json"))
V2_PHONES = {"P003", "P007", "P010", "P015", "P018"}
LIMITS_TO_SET = [("P004", {"spo2": [85, 100]}, "Hypercapnic respiratory failure confirmed on blood gas; target 88-92%"),
                 ("P012", {"heart_rate": [50, 100]}, "Two weeks after heart surgery: cardiologist asks for a page above 100")]


def teaching_status(heart, spo2, systolic, temp, glucose, condition=""):
    """The points rule used to label simulated readings (invented for teaching; not a clinical score).
    For a COPD patient the oxygen points follow the idea of NEWS2 SpO2 Scale 2; after heart surgery, a heart rate over 100 is serious."""
    if condition.startswith("COPD"):
        oxygen = 3 if spo2 < 85 else 1 if spo2 < 88 else 0
    else:
        oxygen = 3 if spo2 < 91 else 1 if spo2 < 94 else 0
    if condition.startswith("Two weeks after heart surgery"):
        pulse = 3 if heart > 100 else 2 if heart < 50 else 0
    else:
        pulse = 2 if heart < 50 or heart > 120 else 1 if heart > 100 else 0
    points = (pulse + oxygen
              + (3 if systolic < 90 or systolic > 200 else 1 if systolic < 100 or systolic > 170 else 0)
              + (2 if temp > 39 or temp < 35.5 else 1 if temp > 38 else 0)
              + (0 if glucose is None else 3 if glucose < 70 or glucose > 300 else 1 if glucose > 220 else 0))
    return "Critical" if points >= 3 else "Warning" if points >= 1 else "Normal"


def to_app_2(reading):
    """What app 2.0 sends: 'spo2' is now 'SpO2', and glucose is in mmol/L (the UK unit) instead of mg/dL."""
    r = dict(reading)
    r["SpO2"] = r.pop("spo2")
    if r["glucose"] is not None:
        r["glucose"], r["glucose_unit"] = round(r["glucose"] / 18, 1), "mmol/L"
    r["app_version"] = "2.0"
    return r


def make_readings(seed=8):
    """Readings for every patient, in the order they arrive, each with its true status."""
    rs = np.random.RandomState(seed)
    start = datetime(2026, 11, 17, 9, 0)
    out = []
    window = lambda a, b: slice(min(a, MINUTES), min(b, MINUTES))
    for pid, p in PATIENTS.items():
        base_hr, base_sys = rs.normal(72, 7), rs.normal(118, 9) + 6 * p["risk_level"]
        k = np.zeros(MINUTES)
        if pid not in ("P004", "P007", "P012", "P015") and rs.rand() < 0.10 * p["risk_level"] + 0.05:   # an unwell spell
            s0 = rs.randint(0, max(1, MINUTES - 12))
            k[s0:s0 + rs.randint(6, 15)] = rs.uniform(0.6, 1.4)
        story = {"hr": np.zeros(MINUTES), "spo2": np.zeros(MINUTES), "glucose": np.full(MINUTES, np.nan)}
        if pid == "P012":
            story["hr"][window(10, 22)] = 35                   # after heart surgery: the heart rate climbs
        if pid == "P015":
            story["spo2"][window(20, 28)] = -9.5               # oxygen falls...
            story["hr"][window(20, 28)] = 26                   # ...and the heart rate rises
        if pid == "P007":
            story["glucose"][window(8, 15)] = 55               # a "hypo": blood sugar falls
        for m in range(MINUTES):
            heart = base_hr + rs.normal(0, 6) + k[m] * rs.choice([-22, 38]) + story["hr"][m]
            spo2 = min(100, rs.normal(97, 1.1) - k[m] * rs.uniform(2, 7)) + story["spo2"][m]
            if pid == "P004":                                  # COPD: this patient's oxygen is usually 88 to 92%
                spo2 = min(100, rs.normal(90.3, 1.1)) - (rs.uniform(5.5, 8) if 15 <= m <= 20 else 0)
            systolic = base_sys + rs.normal(0, 8) + k[m] * rs.choice([-35, 55])
            temp = rs.normal(36.8, 0.3) + k[m] * rs.uniform(0, 2.2)
            glucose = round(rs.normal(135, 25) + k[m] * rs.choice([-45, 150])) if p["diabetic"] else None
            if glucose is not None and not np.isnan(story["glucose"][m]):
                glucose = round(story["glucose"][m] + rs.uniform(-6, 6))
            t = start + timedelta(minutes=m)
            r = {"reading_id": f"{pid}-{m + 1:03d}", "patient_id": pid, "time": t.isoformat(timespec="seconds"), "app_version": "1.4",
                 "heart_rate": round(heart), "spo2": round(spo2, 1), "systolic_bp": round(systolic),
                 "diastolic_bp": round(0.55 * systolic + rs.normal(12, 5)), "temperature": round(temp, 1), "glucose": glucose}
            truth, arrives, fault = teaching_status(heart, spo2, systolic, temp, glucose, p.get("condition", "")), t, ""
            if FAULTS:
                u = rs.rand()
                if u < 0.01:
                    r["heart_rate"], truth, fault = 250, "sensor error", "glitch"
                elif u < 0.04:
                    r[["heart_rate", "spo2", "systolic_bp", "temperature"][rs.randint(4)]] = None
                if rs.rand() < 0.02:
                    arrives += timedelta(minutes=5)
            if APP_V2 and pid in V2_PHONES:
                r = to_app_2(r)
            out.append((arrives, r, truth, fault))
            if FAULTS and rs.rand() < 0.03:
                out.append((arrives + timedelta(seconds=10), r, truth, "resend"))
    if FAULTS:
        out.append((start, {**out[0][1], "reading_id": "P099-001", "patient_id": "P099"}, "unknown", "stranger"))
    if OUTAGE:                                                   # my addition: one phone goes quiet (silence alarm)
        pid, _, span = OUTAGE.partition("@")
        first, _, last = span.partition("-")
        off = range(int(first), int(last) if last else MINUTES)
        out = [x for x in out if not (x[1]["patient_id"] == pid and int(x[1]["reading_id"][-3:]) - 1 in off)]
    return [(r, truth, fault) for _, r, truth, fault in sorted(out, key=lambda x: x[0])]


def backoff_delay(attempt, base=0.5, cap=8.0):
    """Week 7: wait longer after each failed try, with jitter so phones do not all retry together."""
    return random.uniform(0, min(cap, base * 2 ** attempt))


def log_in(username, password):
    """POST /login. The token, or None (with the reason printed)."""
    try:
        reply = requests.post(f"{API_URL}/login", json={"username": username, "password": password}, timeout=10)
    except requests.exceptions.RequestException:
        return None
    if reply.status_code != 200:
        print(f"   {username} could not log in: {reply.status_code} {reply.json().get('outcome')}", flush=True)
        return None
    return reply.json()["token"]


def phone_tokens():
    """Each patient's phone logs in with its own key. A phone without a key (P099, the stranger) gets no token."""
    if not DEVICE_KEYS_PATH.exists():
        print(f"No phone keys at {DEVICE_KEYS_PATH}: run  python -m tools.create_users", flush=True)
        return {}
    keys = json.loads(DEVICE_KEYS_PATH.read_text())
    return {pid: token for pid, key in keys.items() if (token := log_in(pid, key))}


def send(reading, token=None, tries=6):
    """POST one reading, with the phone's token. If the API cannot be reached, back off and try again."""
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    for attempt in range(tries):
        try:
            reply = requests.post(f"{API_URL}/readings", json=reading, headers=headers, timeout=5)
            return reply.status_code, reply.json()
        except requests.exceptions.RequestException:
            time.sleep(backoff_delay(attempt))
    return "gave up", {}


def wait_for_api(tries=10):
    for attempt in range(tries):
        try:
            if requests.get(f"{API_URL}/health", timeout=3).ok:
                return True
        except requests.exceptions.RequestException:
            pass
        time.sleep(backoff_delay(attempt))
    return False


def seed_limits():
    """Requirement 10: C01 logs in and sets two patients' own limits, through the API, before the readings start."""
    password = os.environ.get("SEED_PASSWORD", "")
    token = log_in("C01", password) if password else None
    if token is None:
        print("SEED_LIMITS: no log-in for C01 (is SEED_PASSWORD set in .env?), so P004's and P012's limits were not set", flush=True)
        return
    for pid, limits, reason in LIMITS_TO_SET:
        reply = requests.put(f"{API_URL}/patients/{pid}/thresholds", json={"limits": limits, "reason": reason},
                             headers={"Authorization": f"Bearer {token}"}, timeout=5)
        print(f"C01 sets {pid}'s limits {limits}: {reply.status_code}", flush=True)


def main():
    print(f"Simulator: {len(PATIENTS)} patients, {MINUTES} minutes, faults {'on' if FAULTS else 'off'}, "
          f"app 2.0 {'on' if APP_V2 else 'off'}, API at {API_URL}", flush=True)
    if not wait_for_api():
        print("The API did not answer /health. Is it running?", flush=True)
        return
    health = requests.get(f"{API_URL}/health", timeout=3).json()
    print(f"API settings: seam = {health.get('seam', '?')}, alerting = {health.get('alerting', '?')}, "
          f"log-in {health.get('log_in', 'not required')}", flush=True)
    tokens = phone_tokens()
    print(f"Phones logged in: {len(tokens)} of {len(PATIENTS)}", flush=True)
    if SEED_LIMITS:
        seed_limits()
    readings = make_readings()
    codes, ms, real_rejected, replies = Counter(), [], [], {}
    began = time.perf_counter()
    for reading, truth, fault in readings:
        t0 = time.perf_counter()
        code, body = send(reading, tokens.get(reading["patient_id"]))
        ms.append((time.perf_counter() - t0) * 1000)
        codes[code] += 1
        if code == 201:
            replies[f"{reading['patient_id']}@{reading['time']}"] = body
        if code == 422 and truth != "sensor error":         # a REAL reading the API threw away
            real_rejected.append((reading["reading_id"], truth, body.get("problems")))
        time.sleep(SPEED)
    took = time.perf_counter() - began
    # The summary comes from the API's replies to the phones: the simulator may not read any clinician's data.
    key = lambda r: f"{r['patient_id']}@{r['time']}"
    truth_of = {key(r): truth for r, truth, _ in readings}
    pages = {k for k, b in replies.items() if b.get("level") == "page"}
    reviews = sum(b.get("level") == "review" for b in replies.values())
    critical = {k for k, t in truth_of.items() if t == "Critical"}
    print(f"Sent {len(readings)} readings in {took:.1f} s ({len(readings) / took:.0f} per second)")
    print("Replies:", {str(k): v for k, v in sorted(codes.items(), key=str)})
    print(f"Pages: {len(pages)} (false: {sum(truth_of.get(k) != 'Critical' for k in pages)}) | reviews: {reviews} | "
          f"Critical readings with no page: {len(critical - pages)}")
    print("Pages per clinician:", dict(sorted(Counter(PATIENTS[k.split('@')[0]]["clinician"] for k in pages).items())))
    print(f"Stored with SpO2 missing: {sum(b.get('vitals', {}).get('spo2', 0) is None for b in replies.values())} of {len(replies)}")
    print(f"Real readings rejected as impossible: {len(real_rejected)}")
    for rid, truth, problems in real_rejected[:8]:
        print(f"   {rid} (truly {truth}): {problems}")
    if len(real_rejected) > 8:
        print(f"   ... and {len(real_rejected) - 8} more")
    print(f"Refused (401/403): {codes[401] + codes[403]} (the stranger P099 has no phone key, so its readings get 401)")
    print(f"Response time: median {np.median(ms):.1f} ms, p95 {np.percentile(ms, 95):.1f} ms", flush=True)


if __name__ == "__main__":
    main()
