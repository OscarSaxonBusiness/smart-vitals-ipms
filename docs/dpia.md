# Data protection impact assessment (screening and summary): Smart Vitals

A short DPIA in the shape of the ICO's process. This is a student prototype with **simulated data only**; a real DPIA is owned by MedLink's Data Protection Officer. This is what I would hand them.

## 1 · Is a DPIA needed?

Yes. Several of the ICO's high-risk indicators apply:

- [x] **Large-scale processing of special category data** (Article 35(3)(b)): continuous vital signs for every enrolled patient, every minute.
- [x] **Innovative technology:** wearables, a machine learning model and automated alerts.
- [x] **Data about vulnerable people:** older patients, people with long-term conditions.
- [ ] **Combining or matching data sets:** not in the prototype; it would apply if readings were joined to GP records.
- [x] **Decisions or alerts that affect someone's care:** a missed or false page changes what a clinician does.

## 2 · The processing

| Question | Answer |
|---|---|
| What data, from whom? | From each enrolled patient's wearable: heart rate, SpO2, blood pressure, temperature, glucose (diabetes only), with a time and a pseudonymous patient ID. From MedLink: the patient's risk level, conditions, age and assigned clinician. Clinicians' usernames and password fingerprints |
| How many people, how often? | Prototype: 20 simulated patients, 4 clinicians, one reading a minute (about 29,000 readings a day). A pilot of 500 patients would be 720,000 readings a day |
| Where is it kept, and for how long? | In the API's database (SQLite on a Docker volume). The prototype keeps everything until `docker compose down -v`; a real system needs a retention schedule (see 4) |
| Who can see it? | Each patient's own clinician (readings, alerts, limits). Admins: the access log only, no vitals. Phones: send only, for their own patient. Checked on every request (`docs/threat-model.md`) |
| What is it for? | Spotting deterioration at home early and alerting the patient's own clinician (direct care) |

## 3 · Who would you consult?
MedLink's DPO and Caldicott Guardian; the clinical safety officer (DCB0129/DCB0160); clinicians who would receive the pages; a patient panel, including older patients and people without smartphones; IT security; the wearable supplier (as a processor).

## 4 · Lawful, necessary and proportionate

- **Lawful basis (Article 6) and condition for health data (Article 9):** Article 6(1)(e) public task (an NHS-funded provider delivering care), with Article 9(2)(h) provision of health care, under the duty of confidentiality owed by health professionals. Consent is not the right basis for direct care, but patients would choose whether to wear the device.
- **Data minimisation:** no names, addresses, NHS numbers, location or raw sensor waveforms; one summary reading a minute; glucose only for patients with diabetes. Age could be an age band; time could be to the minute (it already is).
- **Retention:** readings needed for trends: e.g. 90 days, then deleted; alerts and limit changes kept with the care record under the NHS Records Management Code; access logs for audit. The prototype has no automatic deletion yet: stated as a limitation.
- **Transparency:** a privacy notice in plain English: what is measured, who sees it, that an algorithm flags readings but a clinician decides, how long it is kept, and how to stop.
- **Research use:** only if separately agreed. Share generalised data (age bands, risk level, no IDs, k-anonymity of at least 5, class project Step 6), or synthetic data. With rare conditions, generalised data can still identify someone, so it is still personal data and needs its own basis.

## 5 · Risks to people

| Risk to the patient | Likelihood | Severity | Overall |
|---|---|---|---|
| A real emergency gets no page (model blind spot, app update hides SpO2) | Possible | Severe | High |
| Someone who is not their clinician reads their health data | Possible | Significant | Medium |
| Too many false pages, so real ones are ignored (alarm fatigue) | Possible | Significant | Medium |
| The model works less well for some groups (e.g. patients with diabetes) | Possible | Significant | Medium |
| Patients without a smartphone or signal are left out | Likely | Significant | Medium |
| A breach of the database or a leaked key | Remote (prototype) | Severe | Medium |

## 6 · Measures

| Risk | Measure | Effect on the risk | Evidence |
|---|---|---|---|
| Missed emergency | Adapter + strict contract; improved model (ADR 7); rule safety net; per-patient limits; anomaly reviews; silence alarm; "No oxygen data" flag | High → Medium | Missed Critical 28 → 1 end to end; model recall 0.919; seam test (`docs/results/end_to_end.md`) |
| Unauthorised access | Tokens, roles and ownership checks; access log; lockout | Medium → Low | 17 of 17 doors; 16 log-in and security tests |
| Alarm fatigue | Validation and de-duplication; personal ranges turn some pages into reviews | Medium → Low | 0 duplicate pages; 3 false pages in 614 readings |
| Unfair performance | Recall checked per group; retraining (ADR 7); safety net for glucose | Medium → Low (monitor) | Diabetes recall 0.88 → 0.94 (5 folds) |
| Digital exclusion | Loan a phone/gateway; phone support; a non-app route | Medium → Low (if funded) | Not built: a MedLink service decision |
| Breach | Secrets outside Git and images; passwords only as fingerprints; model fingerprint | Medium → Low | `test_secrets_stay_out_of_git_and_images`; `test_api_refuses_a_swapped_model` |

## 7 · If there is a breach

The DPO decides, with the Caldicott Guardian and IT security. If there is a risk to people's rights and freedoms, MedLink reports it to the ICO **within 72 hours** of becoming aware (Article 33), and records it even if not reported. If the risk is high (e.g. health data readable by an outsider), MedLink tells the affected patients **without undue delay** (Article 34), in plain language: what happened, what data, what MedLink is doing, and who to contact. Technically: run `python -m tools.create_users --reset` (new keys and passwords), revoke the leaked secrets, check the access log, and log it in the progress log.
