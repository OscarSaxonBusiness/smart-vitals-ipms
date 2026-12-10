# Comparing approaches (Output 1, LO1)

The brief asks me to *critically evaluate at least two approaches and justify my choice against the alternatives*. My own measurements come first, then published sources.

## Comparison 1: which model?

All scores are on patients the model never saw: 5-fold GroupKFold by patient over 1,800 readings (210 Critical). Produced by `python -m experiments.compare_models`; full table and confusion matrices in [`results/model_comparison.md`](results/model_comparison.md).

| Criterion | A: Logistic regression | B: Random forest (chosen) | C: Gradient boosting | D: Decision tree |
|---|---|---|---|---|
| Recall for Critical (unseen patients) | 0.714 | **0.895** | 0.857 | 0.767 |
| Critical readings missed (of 210) | 60 | **22** | 30 | 49 |
| Critical called Normal (the worst miss) | 12 | **10** | 11 | 12 |
| F1 (macro) | 0.656 | 0.853 | **0.858** | 0.767 |
| False Critical alarms (any non-Critical called Critical) | 37 | 25 | 24 | **22** |
| Normal readings called Critical, per 100 Normal | 0.14 | 0.07 | 0.07 | 0.07 |
| Can a clinician see why it decided? | Yes: one weight per vital | Partly: feature importance, not one rule | Partly | Yes: a short list of if-then rules |
| Size and speed (could it run on the edge?) | 2 KB, ~1 ms: yes | 5.3 MB, ~10 ms: on a phone, not a watch | 1 MB, ~3 ms: on a phone | 7 KB, ~1 ms: yes |

The baseline (always Normal) misses all 210 Critical readings, so every model is a real improvement.

**Decision and justification:** I keep the **random forest** (ADR 1, confirmed by the trust scorecard in ADR 6). My main measure is recall for Critical, because a missed Critical is a patient in danger with no alert (assumption A3), and the forest misses the fewest: 22 of 210, against 30 for gradient boosting and 60 for logistic regression. It does this without more false alarms (25, against 22 to 37 for the others). Gradient boosting has a fractionally higher macro F1 (0.858 against 0.853), but that comes from Normal and Warning readings, not from catching emergencies. The forest's costs are that it is harder to explain than a straight line or a single tree, and that at 5.3 MB it suits the phone or the cloud rather than the watch. Both are acceptable here because the model runs in the cloud (comparison 2), and clinicians see the vitals and the reason for each alert on the dashboard. Its recall (0.895) is still just below my 0.90 target, and `tools.probe_model` showed 16 single-vital emergencies it misses (e.g. glucose 45 called Normal). I first added a rule safety net in the API (ADR 4): end to end, Critical readings with no page fell from 12 to 1 with no extra false pages. I then **retrained the forest** (ADR 7) with 800 augmented single-vital readings and a Critical threshold tuned on training patients only: recall 0.919 (target met), 17 missed instead of 22, recall for patients with diabetes 0.94, and no blind spots, at the cost of 10 more false Critical readings in 1,590. Boosted trees with the same changes reached only 0.862. Of the 17 readings still missed, 12 show no sign of being Critical in the data at all, so the remaining gap is a data problem, not a model one.

**A third approach, unsupervised (ADR 8):** an IsolationForest trained without labels flags 0.8% of Normal readings but 93% of Critical ones, and catches 8 of the 17 the forest misses. It cannot tell which kind of unusual is dangerous, so it raises reviews, not pages: the supervised model decides, the unsupervised one is an independent second opinion. The trust scorecard also shows its weak spots: recall for patients with diabetes (0.69 on one split, 0.88 over five folds) and when SpO2 drops out (0.78, where boosted trees reach 0.88). Random forests are known to work well on small tabular data with little tuning (Breiman, 2001; Grinsztajn, Oyallon and Varoquaux, 2022).

## Comparison 2: where does the processing happen?

Evidence from my earlier edge/cloud assignment and the running system.

| Criterion | Edge (wearable or phone) | Cloud | Split (my design) |
|---|---|---|---|
| Time from a Critical reading to an alert | Fastest on the device, but the alert still needs the network to reach a clinician | One network trip; API median 29.8 ms (p95 36.1 ms) in Docker | Impossible values dropped on the device; classification in the cloud: ~30 ms after arrival |
| Works when the network drops (R9) | Device can warn the patient, clinician cannot be told | Nothing is classified until the network returns | Phone buffers and retries with back-off and jitter; in that assignment only the split design warned the carer during an outage |
| Privacy: what raw data leaves the patient | Least | All raw readings | Valid readings only; glitches stay on the device |
| Battery, cost and carbon | Model on the watch drains battery; a 5.3 MB forest will not fit a watch | Device does little; servers always on | Light checks on the device; sending only when needed cut messages by 39% in that assignment |
| Ease of updating the model | Must update every device | Update one container | Update one container; device rules change rarely |

**Decision and justification:** the **split design**. The cloud holds the model, the history and the clinician dashboard, which all need data from many patients and must be updated in one place, and it answers in about 30 ms. The edge does the cheap jobs that must survive a network drop: rejecting impossible values and buffering readings. This matches the edge-computing case for latency, bandwidth and privacy made by Shi et al. (2016), while keeping the model easy to update.
