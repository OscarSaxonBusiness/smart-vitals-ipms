"""Smart Vitals clinician dashboard (R5 log-in, R1 risk groups, R8 trends, R4 alerts, R10 thresholds).

Run on your own computer (with the API running):   streamlit run dashboard/app.py
In Docker it starts with the rest of the system:    docker compose up --build   ->  http://localhost:8501
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))     # so "dashboard.accounts" imports from any folder

import altair as alt
import pandas as pd
import requests
import streamlit as st

from dashboard.accounts import check_login, display_name

API_URL = os.environ.get("API_URL", "http://127.0.0.1:8000")
VITALS = {"heart_rate": "Heart rate (bpm)", "spo2": "SpO2 (%)", "systolic_bp": "Systolic BP (mmHg)",
          "temperature": "Temperature (°C)"}
VITAL_NAMES = {"heart_rate": "Heart rate", "spo2": "SpO2", "systolic_bp": "Systolic", "diastolic_bp": "Diastolic",
               "temperature": "Temp", "glucose": "Glucose"}
GROUP_BADGE = {"High": "High", "Medium": "Medium", "Low": "Low"}
STATUS_BADGE = {"Critical": "Critical", "Warning": "Warning", "Normal": "Normal", None: "No readings"}
COLOURS = {"High": "#C0392B", "Critical": "#C0392B", "Medium": "#B9770E", "Warning": "#B9770E",
           "Low": "#1E8449", "Normal": "#1E8449"}       # colour always sits next to the word, never on its own

st.set_page_config(page_title="Smart Vitals", layout="wide")


def api(method, path, **kwargs):
    """Every call carries the logged-in clinician's ID, so the API can enforce R5 as well."""
    headers = {"X-Clinician-ID": st.session_state["clinician"]}
    try:
        reply = requests.request(method, f"{API_URL}{path}", headers=headers, timeout=5, **kwargs)
    except requests.RequestException:
        st.error(f"Cannot reach the API at {API_URL}. Is it running?")
        st.stop()
    if reply.status_code == 403:
        st.error("You are not allowed to see this patient.")
        st.stop()
    return reply


# ---- Log-in (R5) ----------------------------------------------------------------------------------
if "clinician" not in st.session_state:
    st.title("Smart Vitals")
    st.caption("Clinician log-in. All patients and data are simulated.")
    with st.form("login"):
        clinician_id = st.text_input("Clinician ID", placeholder="C01")
        password = st.text_input("Password", type="password")
        if st.form_submit_button("Log in"):
            if check_login(clinician_id, password):
                st.session_state["clinician"] = clinician_id.strip().upper()
                st.rerun()
            st.error("Wrong clinician ID or password.")
    st.stop()

me = st.session_state["clinician"]
with st.sidebar:
    st.write(f"Logged in as **{display_name(me)}** ({me})")
    if st.button("Log out"):
        st.session_state.clear()
        st.rerun()
    page = st.radio("View", ["My patients", "Alerts"])

# ---- My patients (R1, R5) -------------------------------------------------------------------------
my_patients = api("GET", "/patients", params={"clinician": me}).json()

if page == "Alerts":
    st.header("Alerts")
    alerts = api("GET", "/alerts", params={"clinician": me}).json()
    if not alerts:
        st.info("No alerts yet.")
    else:
        table = pd.DataFrame([{"Time": a["time"], "Patient": a["patient_id"], "Type": a["status"],
                               "Reason": a.get("reason", "model: Critical"),
                               **{VITAL_NAMES.get(k, k): v for k, v in a["vitals"].items()}} for a in alerts])
        table = table.sort_values("Time", ascending=False)
        c1, c2 = st.columns(2)
        c1.metric("Critical alerts", int((table["Type"] == "Critical").sum()))
        c2.metric("Threshold alerts", int((table["Type"] == "Threshold").sum()))
        st.dataframe(table, hide_index=True, use_container_width=True)
    st.stop()

st.header("My patients")
order = {"High": 0, "Medium": 1, "Low": 2}
overview = pd.DataFrame([{"Patient": p["patient_id"], "Risk": GROUP_BADGE[p["risk_group"]], "Points": p["risk_points"],
                          "Age": p["age"], "Conditions": ", ".join(p["conditions"]) or "none",
                          "Latest": STATUS_BADGE[p["latest_status"]], "Critical alerts": p["critical_alerts"],
                          "_order": order[p["risk_group"]]} for p in my_patients])
overview = overview.sort_values(["_order", "Patient"]).drop(columns="_order")
colour = lambda value: f"color: {COLOURS[value]}; font-weight: 600" if value in COLOURS else ""
st.dataframe(overview.style.map(colour, subset=["Risk", "Latest"]), hide_index=True, use_container_width=True)
st.caption("Risk group = condition points + 1 if aged 75+ + 2 if 3 or more Critical alerts. 0–1 Low, 2–3 Medium, 4+ High.")

# ---- One patient: trends (R8, R6) and thresholds (R10) --------------------------------------------
pid = st.selectbox("Open a patient", overview["Patient"])
patient = next(p for p in my_patients if p["patient_id"] == pid)
st.subheader(f"{pid} · {patient['risk_group']} risk · age {patient['age']}")

history = pd.DataFrame(api("GET", f"/patients/{pid}/readings").json())
limits = api("GET", f"/patients/{pid}/thresholds").json()
thresholds = limits["thresholds"]

tab_trends, tab_thresholds = st.tabs(["Trends", "Alert thresholds"])
with tab_trends:
    if history.empty:
        st.info("No readings for this patient yet. Start the simulator.")
    else:
        history["time"] = pd.to_datetime(history["time"])
        counts = history["status"].value_counts()
        c1, c2, c3 = st.columns(3)
        c1.metric("Normal", int(counts.get("Normal", 0)))
        c2.metric("Warning", int(counts.get("Warning", 0)))
        c3.metric("Critical", int(counts.get("Critical", 0)))
        columns = st.columns(2)
        for i, (vital, label) in enumerate(VITALS.items()):
            data = history[["time", vital, "status"]].dropna()
            line = alt.Chart(data).mark_line(strokeWidth=2, color="#3D5F8C").encode(
                x=alt.X("time:T", title=None), y=alt.Y(f"{vital}:Q", title=label, scale=alt.Scale(zero=False)),
                tooltip=["time:T", alt.Tooltip(f"{vital}:Q", title=label), "status:N"])
            critical = alt.Chart(data[data["status"] == "Critical"]).mark_point(
                size=80, filled=True, color="#C0392B", shape="diamond").encode(x="time:T", y=f"{vital}:Q",
                tooltip=["time:T", alt.Tooltip(f"{vital}:Q", title=label), "status:N"])
            layers = [line, critical]
            if vital in thresholds:                                              # the clinician's own limits
                rules = pd.DataFrame({"limit": thresholds[vital]})
                layers.append(alt.Chart(rules).mark_rule(strokeDash=[4, 4], color="#7A6418").encode(y="limit:Q"))
            columns[i % 2].altair_chart(alt.layer(*layers).properties(height=220), use_container_width=True)
        st.caption("Line = reading · red diamond = Critical · dashed lines = your alert thresholds")

with tab_thresholds:
    st.write("Set limits for this patient. A reading outside them raises a **threshold alert**, "
             "even when the model says Normal. Leave a vital unticked to use the model only.")
    with st.form("thresholds"):
        new = {}
        for vital, label in VITALS.items():
            current = thresholds.get(vital)
            low, high = current or limits["defaults"][vital]
            c1, c2, c3 = st.columns([2, 1, 1])
            use = c1.checkbox(label, value=current is not None, key=f"use_{vital}")
            low = c2.number_input("Low", value=float(low), key=f"low_{vital}")
            high = c3.number_input("High", value=float(high), key=f"high_{vital}")
            if use:
                new[vital] = [low, high]
        if st.form_submit_button("Save thresholds"):
            reply = api("PUT", f"/patients/{pid}/thresholds", json=new)
            if reply.status_code == 200:
                st.success("Saved.")
                st.rerun()
            else:
                st.error("; ".join(reply.json().get("problems", ["Could not save."])))
