# Test plan (Output 4)

Every requirement has at least one test. Automatic tests run with `python -m pytest`: **61 tests, all passing** on 30 November 2026 (Week 8 API 9, containers 5, model 2, simulator 1, Week 9 14, Week 10 16, mine 14). End-to-end runs: `python -m app.main` + `python -m simulator.send_readings` (results in `docs/results/end_to_end.md`).

| ID | Requirement | What I do | Expected | Result and evidence | Pass? |
|---|---|---|---|---|---|
| T1 | R2 | Run the simulator: 20 patients, 30 minutes, faults on, 5 phones on app 2.0 | Every valid reading stored | 614 messages: 589 stored (201), 12 resent copies ignored (200), 12 rejected (422), 1 refused (401, the unknown patient has no key). `docs/results/week9-local.txt` | Pass |
| T2 | R3 | Compare models on unseen patients (5-fold GroupKFold by patient) | Recall for Critical at least 0.90 | Random forest 0.895 (22 of 210 missed); baseline 0.000. `docs/results/model_comparison.md` | Near miss: 0.005 short |
| T3 | R4 | Send one Critical reading for P001 | One page to P001's clinician, with patient ID, vitals, time and reason | `test_critical_reading_raises_one_alert`; end to end: 80 pages, 1 Critical with no page | Pass |
| T4 | R5 | Clinician C02 asks for C01's patient; no token; an edited token | 403; 401; 401 | `test_no_token_no_entry`, `test_who_may_do_what`, `test_risk_list_is_only_for_the_own_clinician`; `tools.try_the_doors`: 17 of 17 | Pass |
| T5 | R6 | Ask for P001's history | All readings, in time order | `test_history_is_in_time_order` (one reading arrives late) | Pass |
| T6 | R8 | Log in as C01 and open P004 | Trend charts; gaps where data is missing, never joined | `test_missing_values_become_gaps`; `docs/results/dashboard_patient.png` | Pass |
| T7 | R9 | A vital is missing (sensor dropout) | No crash, no false alert; dashboard flags a patient with no oxygen data | `test_missing_vital_is_accepted`, `test_dashboard_flags_a_patient_with_no_oxygen_data` | Pass |
| T8 | R9 | A reading arrives 5 minutes late | Stored in time order, no duplicate page | `test_history_is_in_time_order`; end to end: 0 duplicate pages | Pass |
| T9 | R9 | An impossible value arrives (heart rate 300) | Rejected as a sensor error, no page | `test_impossible_value_is_rejected`; end to end: 0 pages on glitches | Pass |
| T10 | R9 | The same message arrives twice | One page only | `test_resent_copy_is_stored_once`, `test_critical_reading_raises_one_alert` | Pass |
| T11 | R9 | App 2.0 sends `SpO2` and glucose in mmol/L | Translated by the adapter; nothing lost silently | Week 9 seam tests; end to end: SEAM=none 58 real readings rejected and 93 stored without SpO2; adapter 0 and 6 | Pass |
| T12 | R10 | C01 sets P004's SpO2 range to 85-100 with a reason; C02 tries the same | C01: saved and audited, SpO2 89 becomes a review, 83 pages. C02: 403. No reason: 422 | Week 9 limit tests; `test_audit_takes_who_from_the_token`; `test_dashboard_form_sets_limits_through_the_api` | Pass |
| T13 | R11 | `docker compose up --build` | API, dashboard and simulator start; secrets only where needed | Week 8 and 10 container tests; my run on 23 Nov (Milestone 1) | Pass (re-run for Milestone 3 on my laptop) |
| T14 | R1 | Group patients by conditions, age and paging history | Correct group; 3 pages move a patient up | `test_risk_groups_from_conditions_and_age`, `test_page_history_raises_risk`, `test_patient_list_shows_risk_group_and_history_moves_it`, `test_every_patient_group_matches_the_models_risk_level` | Pass |
| T15 | R3, R4 | Single-vital emergencies (glucose 45, SpO2 80) | Paged even though the model says Normal or Warning, unless a personal range covers that vital | `test_safety_net_pages_a_single_vital_emergency`, `test_safety_net_respects_a_personal_range`; end to end: missed Critical 12 → 1, false pages 3 → 3 | Pass |
| T17 | R3 | Retrain with augmentation and a tuned threshold; probe one vital at a time | Recall ≥ 0.90 on unseen patients; 0 blind spots | 0.919, 17 missed (was 22); 0 blind spots (was 13); `test_improved_model_has_no_single_vital_blind_spots`, `test_improved_model_pages_a_hypo_by_itself`; `docs/results/improved_model.md` | Pass |
| T18 | R3, R9 | Unsupervised detector on unseen patients; a reading the model calls Warning but is very unusual | Flags mostly abnormal readings; becomes a review, never a page; can be switched off | 96% of flagged readings abnormal, 0.8% of Normal flagged, 8 of 17 misses caught; `test_unusual_reading_becomes_a_review_not_a_page`, `test_anomaly_detector_can_be_switched_off` | Pass |
| T19 | R4, R8 | A Critical reading pages | The alert says why, naming the vitals | `test_a_page_says_why`; dashboard "because of spo2 84 %" | Pass |
| T20 | R9 | A phone stops sending; an oximeter stops reporting SpO2 | Patient flagged as silent after 10 minutes; never-seen patients flagged too | `test_silence_alarm_flags_a_quiet_patient`; end to end with `OUTAGE=P016@18`: "Silent 12 min" | Pass |
| T16 | R5, R7 | A swapped model file; no SECRET_KEY; secrets in Git | API refuses to start; secrets ignored | `test_api_refuses_a_swapped_model`, `test_api_needs_a_real_secret_key`, `test_secrets_stay_out_of_git_and_images` | Pass |

## Bugs found by testing
| Bug | Found by | Fix | Test that stops it coming back |
|---|---|---|---|
| Real Critical blood pressures (54 to 59) rejected as sensor errors | End-to-end run (Milestone 1) | Systolic limit 60 → 40 (ADR 2) | End-to-end summary: "Real readings rejected as impossible: 0" |
| Simulator container crashed: `[python,: not found` | `docker compose up` | Removed the comment after `CMD` in `simulator/Dockerfile` | `docker compose up` |
| App 2.0 readings silently lost their SpO2 | Seam fault test (T11) | Adapter + strict contract (Week 9) | Week 9 seam tests |
| Model calls glucose 45 Normal and SpO2 80 Warning | `tools.probe_model` | Rule safety net (ADR 4), then retraining with single-vital examples (ADR 7) | `test_safety_net_pages_a_single_vital_emergency`, `test_improved_model_has_no_single_vital_blind_spots` |
