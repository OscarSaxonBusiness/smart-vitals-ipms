# Week 9 · Milestone 2: Smart Vitals, end to end

These files add the third part of your system, the **clinician dashboard**, and make the parts work together: an adapter for phones on app 2.0, a contract check, and **per-patient alert limits** (requirement 10). Full instructions and the marking guide are in **Week9_Assignment_Brief**. This page is the quick version.

## 1 · Commit first, then copy

1. In your `smart-vitals-ipms` repository, commit everything from Week 8 (`git add -A`, then `git commit -m "Week 8 milestone"`).
2. Copy everything in this folder into the **root** of the repository. It replaces `app/main.py`, `simulator/send_readings.py`, `data/patients.json` and `docker-compose.yml`, and adds:

```
app/seams.py        the adapter and the contract check          <- you finish 2 functions
app/limits.py       per-patient limits: page, review or nothing  <- you finish 2 functions
dashboard/          the clinician dashboard (a third service)    <- you fill 4 blanks
tools/probe_model.py   what does YOUR model say, one vital at a time?
tests/test_week9.py    14 Week 9 tests
```

3. Run `git diff`. If you changed `app/main.py` or `docker-compose.yml` in Week 8 (for example in Task C or E), copy those changes back in.

Your `app/rules.py` and Dockerfiles from Week 8 are **not** replaced.

## 2 · Make it work (no Docker needed)

1. Finish `app/seams.py` and `app/limits.py` with your class-project answers (Steps 2a to 2d).
2. Fill the blanks in `dashboard/app.py`.
3. Run `pytest`. Every test should pass, the Week 8 ones too.
4. Three terminals:
   * `python -m app.main` (the API, port 8000)
   * `python -m dashboard.app` (the dashboard: open <http://localhost:8080>)
   * `python -m simulator.send_readings` (the phones)
5. Run `python -m tools.probe_model` to see what your model says when one vital changes at a time.

If the API stops with an error about the database, delete `smart_vitals.db` and start it again.

## 3 · Three containers

1. Fill the blanks in `dashboard/Dockerfile` and `docker-compose.yml`.
2. `docker compose up --build`, then open <http://localhost:8080>. The simulator now waits 0.2 s between readings, so you can watch the dashboard fill up.
3. `docker compose down` stops everything. `docker compose down -v` also deletes the stored readings.

## Settings worth knowing

| Where | Setting | What it does |
|---|---|---|
| api | `SEAM` | `none` (Week 8), `strict` (reject unknown fields) or `adapter` (default) |
| api | `ALERTING` | `model` (Week 8) or `personal` (default: your `alert_level`) |
| simulator | `APP_V2` | `on` (default): five phones run app 2.0 |
| simulator | `SEED_LIMITS` | `on` (default): clinician C01 sets P004's and P012's own limits first |
| dashboard | `REFRESH_SECONDS` | how often the clinician's page asks the API again |

## If something goes wrong

| You see | It means |
|---|---|
| `NameError: name '___' is not defined` | a blank is left in the file named in the error |
| `table readings has no column named level` | an old database: the API adds the column itself, so you are running an old `app/main.py` |
| the dashboard says `The API said no (403)` | that clinician may not see that patient: this is requirement 5 working |
| `ConnectionError` in the dashboard | the API is not running, or `API_URL` is wrong |
| `port is already allocated` | something is still running on 8000 or 8080: stop it with `Ctrl + C` or `docker compose down` |

All data is simulated for teaching. The scoring rules and limits are teaching values, not clinical advice.
