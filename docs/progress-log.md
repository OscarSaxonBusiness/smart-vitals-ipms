# Progress log

| Date | What I did (commit) | Requirements done | What is next | What is blocking me |
|---|---|---|---|---|
| 9 Nov | Chose Smart Vitals; design plan presentation (5 slides); set up the repository, Python and Git | Design plan | Notebook 01 | Getting Python and Git to install on Windows (long paths) |
| 10 Nov | Notebook 01: baseline and first random forest on unseen patients (recall for Critical 0.814); ADR 1 | R3 | Milestone 1: the API | None |
| 11 Nov | Filled `app/rules.py` and the simulator back-off; 10 API tests pass ("Fill rules.py and backoff_delay, API tests passing") | R4, R5, R6, R9 | Docker | None |
| 13 Nov | Docker files filled; 17 tests pass ("Fill Docker blanks, all tests passing") | R11 | Run the system end to end | Docker Desktop not installed |
| 17 Nov | Found that real Critical blood pressures were rejected (3 missed); widened the limit; 0 missed; API contract; ADR 2 | R9 | Docker run, risk groups | None |
| 23 Nov | Docker Desktop working (WSL); whole system in containers: 616 readings, 0 Critical missed ("Milestone 1: system runs in Docker") | R2, R11 | Risk groups | Virtual Machine Platform had to be enabled |
| 30 Nov | Risk groups from conditions, age and alert history; compared 5 models; documentation. Then found I had skipped Milestones 2 and 3: merged the Week 9 starter (adapter, per-patient limits, Flask dashboard) and Week 10 starter (log-in, tokens, secrets, threat model, DPIA, second model); added a rule safety net after probing the model (missed Critical 12 → 1) | R1, R4, R5, R8, R9, R10, Output 1, 3, 4 | Docker run of all three services on my laptop, report, rehearse the demo | Time: 11 days left |
| 30 Nov (pm) | Retrained the model with single-vital examples and a tuned threshold (recall 0.919, 0 blind spots, ADR 7); unsupervised anomaly detector (ADR 8); "why this alert?" explanations; silence alarm. Ran everything in Docker on my laptop | R3, R4, R8, R9, Output 1, 4 | Report, rehearse the demo | None |
| Deadline: Fri 11 Dec, 4 pm | | | | |
