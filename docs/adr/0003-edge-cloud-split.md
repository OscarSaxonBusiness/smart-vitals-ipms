# ADR 3: Split the work between the edge (wearable and phone) and the cloud

**Status:** accepted
**Date:** 30 Nov 2026

## Context
Readings come from wearables in patients' homes (R2). The system must classify them (R3), alert clinicians (R4), keep history (R6), and cope with dropped networks, late and duplicate messages (R9). Where should each job run (R11)?

## Options considered
1. **Edge only:** the watch or phone classifies and alerts.
2. **Cloud only:** devices forward every raw reading; everything happens in the cloud.
3. **Split:** devices do cheap checks and buffering; the cloud classifies, stores and alerts.

## Decision
Option 3, the split.

## Evidence
- My earlier edge/cloud assignment: only the split design still warned the carer during a network outage, and sending only when needed cut messages by 39%.
- The chosen model is 5.3 MB and takes ~10 ms per reading: fine for a server, too big for a watch (`docs/approaches.md`).
- In Docker (first full run) the API answered in a median 29.8 ms (p95 36.1 ms) for 616 readings with faults, with 0 Critical missed and 0 duplicate alerts. With log-in, the adapter and the safety net added, the median is 14.7 ms on my machine.

## Consequences
- **Better:** urgent checks survive a network drop; glitches never leave the device; the model, history and dashboard are updated in one place.
- **Worse:** a clinician alert still needs the network, so a long outage delays alerts (the phone buffers and retries with back-off and jitter); two places to keep in step if the validation limits change.
