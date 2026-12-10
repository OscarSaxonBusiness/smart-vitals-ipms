"""Smart Vitals clinician dashboard (Week 10: clinicians log in). A separate service: it only ever asks the API.

Run it on your own computer, with the API running:   python -m dashboard.app
Then open:                                           http://localhost:8080   and log in (see secrets/demo_passwords.txt)

Settings (environment variables; on your own machine they come from .env):
  API_URL           where the API is                                   (default: http://localhost:8000)
  REFRESH_SECONDS   how often the clinician's page asks again           (default: 10)
  DASHBOARD_SECRET  signs the log-in cookie. REQUIRED, at least 32 characters, never in Git
  PORT              the port to listen on                               (default: 8080)

How log-in works: the dashboard sends the username and password to the API's /login and keeps the token it gets back
in a signed cookie (Flask's session). Every request to the API carries that token. The dashboard never sees a
password fingerprint, a patient it may not see, or the database. When the token runs out (15 minutes), the API says
401 and the dashboard asks the clinician to log in again.
"""
import io
import os
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd
import requests
from flask import Flask, Response, redirect, render_template, request, session, url_for

ROOT = Path(__file__).resolve().parents[1]
for line in (ROOT / ".env").read_text().splitlines() if (ROOT / ".env").exists() else []:      # running on your own machine
    if "=" in line and not line.lstrip().startswith("#"):
        os.environ.setdefault(line.split("=", 1)[0].strip(), line.split("=", 1)[1].strip())

API_URL = os.environ.get("API_URL", "http://localhost:8000")
REFRESH_SECONDS = int(os.environ.get("REFRESH_SECONDS", 10))
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9})


class LoggedOut(Exception):
    """The API said 401: no token, or it has run out."""


def http_fetch(method, path, token, json=None):
    """Ask the API, with this clinician's token. Returns (status code, JSON body). If the API cannot be reached: 503."""
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        reply = requests.request(method, f"{API_URL}{path}", json=json, headers=headers, timeout=5)
        return reply.status_code, reply.json()
    except requests.exceptions.RequestException:
        return 503, {"outcome": "the dashboard cannot reach the API", "api": API_URL}


def series(history, vital):
    """The values of one vital, in time order. A missing value becomes NaN ("not a number"): the chart shows a gap."""
    return [r.get(vital) if r.get(vital) is not None else float("nan") for r in history]


def create_app(fetch=http_fetch, secret=None):
    """fetch is how the dashboard talks to the API: over HTTP normally, or straight to a test client in the tests."""
    app = Flask(__name__)
    app.secret_key = secret or os.environ.get("DASHBOARD_SECRET", "")
    if len(app.secret_key) < 32:
        raise RuntimeError("DASHBOARD_SECRET is missing or shorter than 32 characters: run  python -m tools.create_users")
    app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")   # scripts cannot read it; other sites cannot send it

    def ask(method, path, json=None):
        """Ask the API as the logged-in clinician. A 401 means the log-in has run out."""
        code, body = fetch(method, path, session.get("token"), json=json)
        if code == 401:
            raise LoggedOut()
        return code, body

    @app.errorhandler(LoggedOut)
    def logged_out(error):
        session.clear()
        return redirect(url_for("login", message="Please log in (your log-in has run out, or you were not logged in)."))

    @app.context_processor
    def who_is_here():
        return {"me": session.get("who")}

    @app.get("/")
    def start():
        if session.get("who"):
            return redirect(url_for("clinician", cid=session["who"]))
        return redirect(url_for("login"))

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "GET":
            return render_template("login.html", message=request.args.get("message", ""))
        code, body = fetch("POST", "/login", None, json={"username": request.form.get("username", "").strip(),
                                                          "password": request.form.get("password", "")})
        if code != 200:
            message = {401: "Wrong username or password.", 429: "Too many wrong passwords: this account is locked for a while.",
                       503: "The dashboard cannot reach the API."}.get(code, f"Log-in failed ({code}).")
            return render_template("login.html", message=message), code
        if body.get("role") != "clinician":
            return render_template("login.html", message="This dashboard is for clinicians."), 403
        session.clear()
        session["token"], session["who"] = body["token"], request.form["username"].strip()
        return redirect(url_for("clinician", cid=session["who"]))

    @app.get("/logout")
    def logout():
        session.clear()                                 # forget the token and who is logged in
        return redirect(url_for("login", message="You have logged out."))

    @app.get("/clinician/<cid>")
    def clinician(cid):
        code, patients = ask("GET", f"/patients?clinician={cid}")
        if code != 200:
            return render_template("problem.html", code=code, body=patients), code
        for p in patients:
            p["no_oxygen"] = p["missing_spo2"] is not None and p["missing_spo2"] > 0.5
        _, alerts = ask("GET", f"/alerts?clinician={cid}")
        return render_template("clinician.html", cid=cid, patients=patients, alerts=list(reversed(alerts))[:25],
                               pages=sum(a["level"] == "page" for a in alerts), refresh=REFRESH_SECONDS)

    @app.get("/patient/<pid>")
    def patient(pid):
        code, history = ask("GET", f"/patients/{pid}/readings")
        if code != 200:
            return render_template("problem.html", code=code, body=history), code
        _, thresholds = ask("GET", f"/patients/{pid}/thresholds")
        return render_template("patient.html", pid=pid, cid=session.get("who"), latest=history[-1] if history else None,
                               thresholds=thresholds, message=request.args.get("message", ""), refresh=REFRESH_SECONDS)

    @app.post("/patient/<pid>/thresholds")
    def change_limits(pid):
        """The form on the patient page: the dashboard passes the change to the API, which decides."""
        form = request.form
        try:
            body = {"limits": {form["vital"]: [float(form["low"]), float(form["high"])]}, "reason": form.get("reason", "")}
        except ValueError:
            return redirect(url_for("patient", pid=pid, message="Limits must be numbers"))
        code, reply = ask("PUT", f"/patients/{pid}/thresholds", json=body)
        message = "Saved" if code == 200 else f"Not saved ({code}): {'; '.join(reply.get('problems', [reply.get('why', '')]))}"
        return redirect(url_for("patient", pid=pid, message=message))

    @app.get("/chart/<pid>.png")
    def chart(pid):
        """A trend chart (requirement 8): the line breaks where data is missing; pages and reviews are marked."""
        vital = request.args.get("vital", "spo2")
        code, history = ask("GET", f"/patients/{pid}/readings")
        if code != 200:
            return Response(status=code)
        _, thresholds = ask("GET", f"/patients/{pid}/thresholds")
        fig, ax = plt.subplots(figsize=(7.5, 2.4))
        if history:
            times = pd.to_datetime([r["time"] for r in history])
            values = series(history, vital)
            ax.plot(times, values, color="#0B2545", lw=1.4)
            if vital in thresholds["limits"]:
                low, high = thresholds["limits"][vital]
                ax.axhspan(low, high, color="#0F9B9B", alpha=0.12, label=f"{pid}'s own limits")
            for level, style in [("page", dict(marker="v", color="#C0392B")), ("review", dict(marker="o", facecolors="none", edgecolors="#888888"))]:
                marked = [(t, v) for t, v, r in zip(times, values, history) if r.get("level") == level]
                if marked:
                    ax.scatter(*zip(*marked), zorder=3, label=level, **style)
            missing = sum(pd.isna(v) for v in values) / len(values)
            ax.set_title(f"{pid} · {vital} · {missing:.0%} of readings missing this value", loc="left", fontsize=9)
            ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
            if ax.get_legend_handles_labels()[0]:
                ax.legend(frameon=False, fontsize=7, loc="lower left")
        else:
            ax.text(0.5, 0.5, "No readings yet", ha="center", va="center", transform=ax.transAxes)
        buffer = io.BytesIO()
        fig.tight_layout(); fig.savefig(buffer, format="png", dpi=110); plt.close(fig)
        return Response(buffer.getvalue(), mimetype="image/png")

    @app.get("/health")
    def health():
        return {"status": "ok", "api": API_URL}

    return app


if __name__ == "__main__":
    create_app().run(host="0.0.0.0", port=int(os.environ.get("PORT", 8080)))
