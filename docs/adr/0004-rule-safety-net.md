# ADR 4: A rule safety net pages the model's single-vital blind spots

**Status:** accepted; since ADR 7 the model itself has no single-vital blind spots, so the net is now a second layer of defence
**Date:** 30 Nov 2026

## Context
Week 9 Task D: find what the model cannot see and fix it (R3, R4, R9). `python -m tools.probe_model` changes one vital at a time, with everything else normal, and marks where the teaching rule says Critical but the model does not. It found **16 blind spots**:

```
spo2           90: Warn*  88: Warn*  86: Warn*  84: Warn*  82: Warn*  80: Warn*
systolic_bp    70: Warn*  80: Warn*  88: Warn*  205: Norm*  220: Norm*
glucose        45: Norm*  60: Norm*  68: Norm*  320: Warn*  400: Warn*
```

A hypo (glucose 45) called Normal, or SpO2 80% called Warning, is a missed emergency. The model learned that Critical usually means several vitals moving together, because that is what its training data contains.

## Options considered
1. **Retrain** with more single-vital emergencies: fixes the cause, but the labels still come from my simulator, and there are 11 days left.
2. **Per-patient limits only** (Week 9 design C): only helps patients whose clinician has set limits (P004, P012).
3. **A rule safety net in the API:** any vital in a range that is Critical on its own (SpO2 < 91, systolic < 90 or > 200, glucose < 70 or > 300) always pages, whatever the model says, unless that patient's clinician has set a personal range for that vital.

## Decision
Option 3, on top of per-patient limits (`red_flags` in `app/limits.py`, switched on by `SAFETY_NET=on`, the default). A personal range always wins, so the safety net never overrides the clinician (e.g. P004's COPD target of 88-92% still gives a review, not a page).

## Evidence
End to end, 614 readings with faults, app 2.0 phones, the adapter and C01's limits for P004 and P012 (`python -m simulator.send_readings`):

| Alerting | Pages | False pages | Critical readings with no page |
|---|---|---|---|
| Model only (Week 8) | 53 | 3 | 28 |
| + personal limits (Week 9 design C) | 69 | 3 | 12 |
| **+ rule safety net (mine)** | **80** | **3** | **1** |

Tests: `test_safety_net_pages_a_single_vital_emergency`, `test_safety_net_respects_a_personal_range`.

## Consequences
- **Better:** 11 more real emergencies paged, with **no extra false pages**. Each alert now says why it fired ("model: Critical", "own limits: spo2", "safety net: glucose"), so a clinician can see the reason.
- **Worse:** 11 more pages a half-hour across 4 clinicians. The rule copies my teaching labels, so it would need clinical sign-off. Two places (the model and the rule) now decide alerts; the model is still not retrained, so `tools.probe_model` still shows the blind spots: the safety net hides them, it does not cure them.
