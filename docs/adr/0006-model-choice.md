# ADR 6: Keep the random forest, with the safety net, after a trust scorecard

**Status:** accepted; the forest was then retrained in ADR 7
**Date:** 30 Nov 2026

## Context
Output 1 and Week 10 Task E: compare models on more than accuracy before deciding which one Smart Vitals uses.

## Options considered
1. **First model:** random forest (notebook 01).
2. **Second model:** gradient-boosted trees, which handle missing values themselves (notebook 02).
3. **Straight line:** logistic regression.

## Decision
Keep the **random forest**, with the rule safety net (ADR 4) and per-patient limits.

## Evidence
Trust scorecard (`docs/results/trust_scorecard.md`, 12 unseen patients, 59 Critical) and 5-fold comparison (`docs/results/model_comparison.md`, 60 patients, 210 Critical):

| | Forest | Boosted trees | Straight line |
|---|---|---|---|
| Recall for Critical (one split / 5 folds) | **0.814 / 0.895** | 0.797 / 0.857 | 0.695 / 0.714 |
| Precision for Critical (one split) | **0.923** | 0.904 | 0.872 |
| Recall, diabetes (one split) | 0.690 | 0.655 | 0.690 |
| Recall when SpO2 drops out | 0.780 | **0.881** | 0.102 |
| File size | 4.3 MB | 1.0 MB | 3 KB |

## Consequences
- **Better:** the most emergencies caught overall, on one split and across five; the safety net covers its single-vital blind spots.
- **Worse:** lower recall for patients with diabetes on this split (0.69 against 0.93), though the 5-fold check is closer (0.88 against 0.91); boosted trees cope better when the oximeter stops sending. A real pilot should watch recall per group every week and try boosted trees again with more data.
