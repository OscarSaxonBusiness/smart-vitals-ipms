"""Smart Vitals API (Week 10, Milestone 3: locked doors).

Run it on your own computer:   python -m app.main        (first: python -m tools.create_users)
Then open:                     http://localhost:8000/health

Settings come from environment variables (on your own machine, from the .env file that tools.create_users writes):
  SECRET_KEY     the key that signs tokens. REQUIRED, at least 32 characters, never in Git
  USERS_PATH     the accounts file: roles and password fingerprints   (default: secrets/users.json)
  TOKEN_MINUTES  how long a clinician's log-in lasts                  (default: 15)
  MODEL_PATH     the saved model                                      (default: models/first_model.joblib)
  MODEL_SHA256   the model's fingerprint, if you pin it here instead of in the model card (optional)
  PATIENTS_PATH  the patient register                                 (default: data/patients.json)
  DB_PATH        where readings, alerts and the access log are kept   (default: smart_vitals.db)
  PORT           the port to listen on                                (default: 8000)
  SEAM, ALERTING as in Week 9; SAFETY_NET "on" (default) or "off": my rule safety net for the model's blind spots

New in Week 10: POST /login and GET /me; every other endpoint (except /health) needs "Authorization: Bearer <token>";
roles (clinician, device, admin) checked by can_access in app/auth.py; 5 wrong passwords lock an account for 15 minutes;
an access log of every refusal and log-in (GET /access-log, admins only); the API refuses to start without SECRET_KEY,
or if the model file does not match its fingerprint. The X-Clinician-ID header is ignored: it was never proof of anything.
"""
import hashlib
import json
import os
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path

import joblib
import pandas as pd
from flask import Flask, g, jsonify, request

from app.auth import LoginGuard, can_access, load_accounts, make_token, read_env_file, read_token, verify_password
from app.limits import alert_level, breaches, red_flags
from app.risk import risk_group, risk_points                    # R1 (my addition)
from app.rules import LIMITS, VITALS, already_stored, make_alert, problems_in, status_code
from app.seams import adapt, schema_problems

ROOT = Path(__file__).resolve().parents[1]
DEVICE_HOURS = 24                       # a phone logs in again once a day


def file_sha256(path):
    """The SHA-256 fingerprint of a file's bytes."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_checked_model(model_path):
    """Check the model file against its recorded fingerprint BEFORE loading it: loading a joblib file can run code."""
    info = json.loads(model_path.with_suffix(".json").read_text())
    expected = os.environ.get("MODEL_SHA256") or info.get("sha256")
    if not expected:
        raise RuntimeError(f"{model_path.name} has no recorded fingerprint: run  python -m tools.fingerprint_model {model_path}")
    if file_sha256(model_path) != expected:
        raise RuntimeError(f"refusing to start: {model_path.name} does not match its recorded fingerprint (has the file been swapped?)")
    return joblib.load(model_path), info


def create_app(model_path=None, patients_path=None, db_path=None, users_path=None, secret_key=None, clock=time.time):
    app = Flask(__name__)
    secret = (secret_key or os.environ.get("SECRET_KEY", "")).encode()
    if len(secret) < 32:
        raise RuntimeError("SECRET_KEY is missing or shorter than 32 characters: run  python -m tools.create_users  (it writes .env)")
    model_path = Path(model_path or os.environ.get("MODEL_PATH", ROOT / "models" / "first_model.joblib"))
    patients_path = Path(patients_path or os.environ.get("PATIENTS_PATH", ROOT / "data" / "patients.json"))
    users_path = Path(users_path or os.environ.get("USERS_PATH", ROOT / "secrets" / "users.json"))
    db_path = str(db_path or os.environ.get("DB_PATH", ROOT / "smart_vitals.db"))
    token_minutes = int(os.environ.get("TOKEN_MINUTES", 15))
    seam = os.environ.get("SEAM", "adapter")
    alerting = os.environ.get("ALERTING", "personal")
    safety_net = os.environ.get("SAFETY_NET", "on") == "on"     # my rule safety net (ADR 4); "off" to compare

    model, info = load_checked_model(model_path)
    patients = json.loads(patients_path.read_text())
    if not users_path.exists():
        raise RuntimeError(f"no accounts file at {users_path}: run  python -m tools.create_users")
    accounts = load_accounts(users_path)
    guard = LoginGuard()

    def db():
        if "db" not in g:
            g.db = sqlite3.connect(db_path)
        return g.db

    @app.teardown_appcontext
    def close_db(error):
        connection = g.pop("db", None)
        if connection is not None:
            connection.close()

    with sqlite3.connect(db_path) as setup:
        setup.execute("CREATE TABLE IF NOT EXISTS readings (reading_id TEXT UNIQUE, patient_id TEXT, time TEXT, status TEXT, data TEXT)")
        setup.execute("CREATE TABLE IF NOT EXISTS alerts (alert_id INTEGER PRIMARY KEY, reading_id TEXT, patient_id TEXT, clinician_id TEXT, data TEXT)")
        setup.execute("CREATE TABLE IF NOT EXISTS thresholds (patient_id TEXT PRIMARY KEY, limits TEXT)")
        setup.execute("CREATE TABLE IF NOT EXISTS audit (time TEXT, clinician_id TEXT, patient_id TEXT, old TEXT, new TEXT, reason TEXT)")
        setup.execute("CREATE TABLE IF NOT EXISTS access_log (time TEXT, who TEXT, did TEXT, target TEXT, outcome TEXT)")
        for table, column in [("readings", "level"), ("alerts", "level"), ("alerts", "time")]:
            if column not in [row[1] for row in setup.execute(f"PRAGMA table_info({table})")]:
                setup.execute(f"ALTER TABLE {table} ADD COLUMN {column} TEXT")

    def now_text():
        return datetime.fromtimestamp(clock(), timezone.utc).isoformat(timespec="seconds")

    def log(who, did, target, outcome):
        db().execute("INSERT INTO access_log VALUES (?, ?, ?, ?, ?)", (now_text(), who, did, str(target), outcome))
        db().commit()

    def caller():
        """The claims in the request's token, or None. Identity comes ONLY from a token the API signed."""
        auth = request.headers.get("Authorization", "")
        return read_token(auth[7:].strip(), secret, clock()) if auth.startswith("Bearer ") else None

    def refuse(claims, did, target, why="you may not do this"):
        if claims is None:
            log("unknown", did, target, "401 not logged in")
            return jsonify({"outcome": "log in first"}), 401, {"WWW-Authenticate": "Bearer"}
        log(claims["sub"], did, target, "403 forbidden")
        return jsonify({"outcome": "forbidden", "why": why}), 403

    def limits_for(patient_id):
        row = db().execute("SELECT limits FROM thresholds WHERE patient_id = ?", (patient_id,)).fetchone()
        return {vital: tuple(pair) for vital, pair in json.loads(row[0]).items()} if row else {}

    @app.post("/login")
    def login():
        body = request.get_json(silent=True) or {}
        who, password = str(body.get("username", "")), str(body.get("password", ""))
        wait = guard.locked_for(who, clock())
        if wait:
            log(who, "login", who, "429 locked")
            return jsonify({"outcome": "too many wrong passwords: try again later"}), 429, {"Retry-After": str(wait)}
        account = accounts.get(who)
        if account is None or not verify_password(password, account["salt"], account["hash"]):
            guard.failed(who, clock())
            log(who, "login", who, "401 wrong username or password")
            return jsonify({"outcome": "wrong username or password"}), 401      # never say which one was wrong
        guard.succeeded(who)
        minutes = DEVICE_HOURS * 60 if account["role"] == "device" else token_minutes
        now = int(clock())
        token = make_token({"sub": who, "role": account["role"], "iat": now, "exp": now + 60 * minutes}, secret)
        log(who, "login", who, "200 ok")
        return jsonify({"token": token, "role": account["role"], "expires_in": 60 * minutes})

    @app.get("/me")
    def me():
        claims = caller()
        if claims is None:
            return refuse(None, "me", "-")
        return jsonify({"sub": claims["sub"], "role": claims["role"], "exp": claims["exp"]})

    @app.post("/readings")
    def receive_reading():
        claims = caller()
        reading = request.get_json(silent=True) or {}
        if claims is None or not can_access(claims, "send", reading.get("patient_id"), patients):
            return refuse(claims, "send", reading.get("patient_id"), "a phone may send readings only for its own patient")
        if seam == "adapter":
            reading = adapt(reading)
        problems = (schema_problems(reading) if seam in ("strict", "adapter") else []) + problems_in(reading)
        if problems:
            return jsonify({"outcome": "invalid", "problems": problems}), status_code("invalid")
        patient = patients[reading["patient_id"]]
        if already_stored(db(), reading["reading_id"]):
            return jsonify({"outcome": "duplicate", "reading_id": reading["reading_id"]}), status_code("duplicate")
        row = pd.DataFrame([{f: reading.get(f, patient.get(f)) for f in info["features"]}], columns=info["features"]).astype(float)
        status = str(model.predict(row)[0])
        if alerting == "personal":
            level = alert_level(status, reading, limits_for(reading["patient_id"]))
        else:
            level = "page" if status == "Critical" else "none"
        own = limits_for(reading["patient_id"])
        flags = red_flags(reading, own) if safety_net else []
        if flags and level != "page":                     # my rule safety net: the model's blind spots always page
            level = "page"
        level = None if level == "none" else level
        crossed = breaches(reading, own) if alerting == "personal" else []
        reason = ("own limits: " + ", ".join(crossed) if crossed else "model: Critical" if status == "Critical" and level == "page"
                  else "safety net: " + ", ".join(flags) if flags else f"model: {status}, normal for this patient" if level else "")
        try:
            db().execute("INSERT INTO readings (reading_id, patient_id, time, status, data, level) VALUES (?, ?, ?, ?, ?, ?)",
                         (reading["reading_id"], reading["patient_id"], reading["time"], status, json.dumps(reading), level))
        except sqlite3.IntegrityError:
            return jsonify({"outcome": "duplicate", "reading_id": reading["reading_id"]}), status_code("duplicate")
        if level:
            alert = {**make_alert(reading, status, patient), "level": level, "reason": reason}
            db().execute("INSERT INTO alerts (reading_id, patient_id, clinician_id, data, level, time) VALUES (?, ?, ?, ?, ?, ?)",
                         (reading["reading_id"], reading["patient_id"], alert["clinician_id"], json.dumps(alert), level, reading["time"]))
            if level == "page":
                print(f"PAGE to {alert['clinician_id']}: {reading['patient_id']} is {status} at {reading['time']} ({reason})", flush=True)
        db().commit()
        return jsonify({"outcome": "created", "reading_id": reading["reading_id"], "status": status,
                        "alert": level is not None, "level": level or "none",
                        "vitals": {v: reading.get(v) for v in VITALS}}), status_code("created")     # what was stored

    @app.get("/patients/<patient_id>/readings")
    def patient_history(patient_id):
        claims = caller()
        if patient_id not in patients:
            return jsonify({"outcome": "unknown patient"}), 404
        if not can_access(claims, "read", patient_id, patients):
            return refuse(claims, "read", patient_id, "only this patient's own clinician may see their readings")
        rows = db().execute("SELECT status, level, data FROM readings WHERE patient_id = ? ORDER BY time", (patient_id,)).fetchall()
        return jsonify([{**json.loads(data), "status": status, "level": level or "none"} for status, level, data in rows])

    def own_list(claims, did):
        """GET /patients and GET /alerts: a clinician's own list only. ?clinician= may be left out."""
        asked = request.args.get("clinician") or (claims or {}).get("sub", "")
        if claims is None or claims.get("role") != "clinician" or claims["sub"] != asked:
            return None, refuse(claims, did, asked, "a clinician may list only their own patients and alerts")
        return asked, None

    @app.get("/patients")
    def clinician_patients():
        clinician, refused = own_list(caller(), "list patients")
        if refused:
            return refused
        out = []
        for pid, p in sorted(patients.items()):
            if p["clinician"] != clinician:
                continue
            rows = db().execute("SELECT time, status, level, data FROM readings WHERE patient_id = ? ORDER BY time DESC LIMIT 30",
                                (pid,)).fetchall()
            pages = db().execute("SELECT COUNT(*) FROM alerts WHERE patient_id = ? AND level = 'page'", (pid,)).fetchone()[0]
            out.append({"patient_id": pid, "condition": p.get("condition", ""), "limits": limits_for(pid), "pages": pages,
                        "age": p.get("age"), "conditions": p.get("conditions", []),                  # R1: risk group from
                        "risk_points": risk_points(p, pages), "risk_group": risk_group(p, pages),    # conditions, age, history
                        "readings": len(rows), "latest_time": rows[0][0] if rows else None,
                        "latest_status": rows[0][1] if rows else None, "latest_level": (rows[0][2] or "none") if rows else None,
                        "missing_spo2": round(sum(json.loads(d).get("spo2") is None for *_, d in rows) / len(rows), 2) if rows else None})
        return jsonify(out)

    @app.get("/patients/<patient_id>/thresholds")
    def get_thresholds(patient_id):
        claims = caller()
        if patient_id not in patients:
            return jsonify({"outcome": "unknown patient"}), 404
        if not can_access(claims, "read", patient_id, patients):
            return refuse(claims, "read limits", patient_id, "only this patient's own clinician may see their limits")
        changes = db().execute("SELECT time, clinician_id, old, new, reason FROM audit WHERE patient_id = ? ORDER BY time",
                               (patient_id,)).fetchall()
        return jsonify({"patient_id": patient_id, "limits": limits_for(patient_id),
                        "changes": [{"time": t, "clinician_id": c, "old": json.loads(o), "new": json.loads(n), "reason": r}
                                    for t, c, o, n, r in changes]})

    @app.put("/patients/<patient_id>/thresholds")
    def set_thresholds(patient_id):
        """Requirement 10: the patient's own clinician sets their limits, with a reason. The audit log takes WHO from the token."""
        claims = caller()
        if patient_id not in patients:
            return jsonify({"outcome": "unknown patient"}), 404
        if not can_access(claims, "change limits", patient_id, patients):
            return refuse(claims, "change limits", patient_id, "only this patient's own clinician may change their limits")
        body = request.get_json(silent=True) or {}
        problems = [] if str(body.get("reason", "")).strip() else ["a reason is required (it goes in the audit log)"]
        new_limits = body.get("limits") or {}
        if not new_limits:
            problems.append("limits are missing, e.g. {\"spo2\": [85, 100]}")
        for vital, pair in new_limits.items():
            if vital not in LIMITS:
                problems.append(f"{vital} is not a vital")
            elif not (isinstance(pair, list) and len(pair) == 2 and all(isinstance(x, (int, float)) for x in pair)):
                problems.append(f"{vital}: give two numbers, [low, high]")
            elif not (LIMITS[vital][0] <= pair[0] < pair[1] <= LIMITS[vital][1]):
                problems.append(f"{vital}: {pair[0]} to {pair[1]} is not a possible range")
        if problems:
            return jsonify({"outcome": "invalid", "problems": problems}), status_code("invalid")
        old = limits_for(patient_id)
        new = {**old, **{vital: tuple(pair) for vital, pair in new_limits.items()}}
        db().execute("INSERT OR REPLACE INTO thresholds VALUES (?, ?)", (patient_id, json.dumps(new)))
        db().execute("INSERT INTO audit VALUES (?, ?, ?, ?, ?, ?)", (now_text(), claims["sub"], patient_id, json.dumps(old),
                     json.dumps(new), body["reason"].strip()))
        db().commit()
        print(f"LIMITS {patient_id} changed by {claims['sub']}: {old} -> {new} ({body['reason'].strip()})", flush=True)
        return jsonify({"outcome": "updated", "patient_id": patient_id, "limits": new})

    @app.get("/alerts")
    def list_alerts():
        clinician, refused = own_list(caller(), "list alerts")
        if refused:
            return refused
        level = request.args.get("level")
        query, args = "SELECT data, level FROM alerts WHERE clinician_id = ?", [clinician]
        if level:
            query, args = query + " AND level = ?", args + [level]
        rows = db().execute(query + " ORDER BY time", args).fetchall()
        return jsonify([{**json.loads(data), "level": lv or "page"} for data, lv in rows])

    @app.get("/access-log")
    def access_log():
        """Security monitoring, for MedLink IT: who tried what. Admins only; it holds no vitals."""
        claims = caller()
        if claims is None or claims.get("role") != "admin":
            return refuse(claims, "read access log", "-", "only an admin may read the access log")
        rows = db().execute("SELECT time, who, did, target, outcome FROM access_log ORDER BY rowid DESC LIMIT 200").fetchall()
        return jsonify([dict(zip(["time", "who", "did", "target", "outcome"], r)) for r in rows])

    @app.get("/health")
    def health():
        """Open to all, for the container health check: no patient data here."""
        stored = db().execute("SELECT COUNT(*) FROM readings").fetchone()[0]
        return jsonify({"status": "ok", "labels": info["labels"], "readings_stored": stored, "seam": seam, "alerting": alerting,
                        "log_in": "required", "model_sha256": info.get("sha256", "")[:12]})

    return app


if __name__ == "__main__":
    read_env_file(ROOT / ".env")
    create_app().run(host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))
