# Assumptions log

The brief: *"You are free to make reasonable assumptions ... All assumptions must be clearly stated in your report."*

| ID | Assumption | Why it is reasonable | What changes if it is wrong |
|---|---|---|---|
| A1 | Each wearable sends one reading a minute | Typical of consumer wearables, and what my earlier edge/cloud simulation used | Faster readings mean more messages: the API handled 38 a second in Docker (median 29.8 ms), so there is headroom |
| A2 | The Normal / Warning / Critical labels come from a points rule (NEWS2-inspired) | No real patient data is allowed, so labels must be simulated | The model may only re-learn my rule: stated as a limitation |
| A3 | Missing a Critical reading is worse than a false alarm | A missed Critical means no help for a patient in danger; a false alarm costs a clinician a minute | If alarm fatigue became the bigger problem, I would tune for precision and raise thresholds |
| A4 | Each patient has exactly one assigned clinician, and only they may see that patient or change their limits | Matches the brief (R4, R5, R10) | Shared care teams would need roles or teams in `can_access` |
| A5 | Values outside the sensor limits (e.g. heart rate 250) are sensor errors, not real | No wearable or human produces them | Limits that are too tight hide real emergencies: this happened with blood pressure 54-59 and was fixed (ADR 2) |
| A6 | A missing vital can be filled with the median and the reading still classified | Short dropouts are common, and dropping the reading would lose the other vitals | A long dropout of a key vital (SpO2) could hide a Critical: a real system should alert on long gaps |
| A7 | Risk group = condition points, +1 for age 75+, +2 for 3 or more pages | Simple, explainable to a clinician, and matches each patient's risk level | Clinicians should review the points; a real trust would use its own scoring |
| A8 | The phone has signal most of the time and can buffer readings when it does not | Back-off design; most homes have mobile data or Wi-Fi | Patients without a smartphone or signal are left out (see ethics) |
| A9 | The containers run inside MedLink's private network, so plain HTTP between them is acceptable for now | A prototype on one machine; tokens already protect every call | On any real network: TLS on every hop |
| A10 | Ages and conditions in `patients.json` are invented to match each patient's risk level | The starter gave only a number; R1 needs conditions | No real-world meaning; only shows the method works |
| A11 | One vital in a range that is Critical on its own (SpO2 < 91, systolic < 90 or > 200, glucose < 70 or > 300) should always page, unless the clinician has set a personal range for it | Each scores 3 points in the labelling rule, and the probe showed the model misses them | If the rule is too strict for some patients, their clinician sets a personal range; clinical sign-off needed |
| A12 | Phones on different app versions will keep changing field names and units without telling the API team | It happened during the project (app 2.0) | The adapter must be updated with every app release; the strict contract makes unknown changes loud |
| A13 | Clinicians check their dashboard often enough that a 10-second refresh is fast enough | A page reaches the screen within 10 s | For instant alerts, push (Server-Sent Events) or a phone notification |
| A14 | An unusual reading is worth a clinician's glance, but not a page | Unusual is not the same as dangerous; reviews cost little | If reviews pile up unread, a real system would need a daily review list or a nurse triage role |
| A15 | The newest reading in the system is "now" for the silence alarm | The simulator replays a fixed morning, so the wall clock would make every patient look silent | A live system uses the real clock, and must also alert when ALL phones go quiet (e.g. the API is down) |
| A16 | Synthetic single-vital readings labelled by my rule are realistic enough to train on | Each one is a calm real reading with one vital moved, labelled by the same rule as the real data | The model learns my rule even more closely; real single-vital emergencies may look different |
