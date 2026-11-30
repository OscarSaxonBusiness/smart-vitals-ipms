# Week 10 · Milestone 3: lock the doors, and a second model

These files put a **log-in** in front of every part of Smart Vitals (requirement 5), keep the **secrets** out of your code, check the **model file** before loading it, and add a **second model** with a trust scorecard. Full instructions and the marking guide are in **Week10_Assignment_Brief**. This page is the quick version.

## 1 · Commit first, then copy

1. In your `smart-vitals-ipms` repository, commit everything from Week 9 (`git add -A`, then `git commit -m "Week 9 milestone"`).
2. Copy everything in this folder into the **root** of the repository. It replaces `app/main.py`, `dashboard/app.py` and its templates, `simulator/send_readings.py`, `docker-compose.yml`, `.gitignore`, `.dockerignore`, `tests/test_api.py` and `tests/test_week9.py`, and adds:

```
app/auth.py                 passwords, tokens, who may do what      <- you finish 4 functions
tools/create_users.py       makes the accounts, keys and .env
tools/fingerprint_model.py  records the model's SHA-256 in its card
tools/try_the_doors.py      Mallory's moves against YOUR API: evidence for the threat model
notebooks/02_second_model.ipynb   a second model and a trust scorecard   <- 5 blanks
docs/threat-model.md, docs/dpia.md   templates                         <- you write these
tests/conftest.py, tests/test_week10.py   16 Week 10 tests
dashboard/templates/login.html
```

3. Run `git diff`. If you changed `app/main.py`, the dashboard or `docker-compose.yml` in Week 9 (for example a rule safety net in Task D), copy those changes back in.
4. Delete `dashboard/templates/start.html`: the log-in page replaces it.

Your `app/rules.py`, `app/seams.py`, `app/limits.py`, Dockerfiles and models are **not** replaced. The Week 8 and 9 tests now log in first: if you added your own tests to those two files, copy them back in.

## 2 · Make it work (no Docker needed)

1. Finish `app/auth.py` with your class-project answers (Steps 2a to 2c).
2. `python -m tools.fingerprint_model` (records your model's fingerprint; run it again whenever you retrain on purpose).
3. `python -m tools.create_users` (writes `.env` and `secrets/`, and prints the demo passwords once: they are also in `secrets/demo_passwords.txt`).
4. `pytest`: every test should pass, the Week 8 and 9 ones too.
5. Three terminals: `python -m app.main`, `python -m dashboard.app`, `python -m simulator.send_readings`. Open <http://localhost:8080> and log in as C01.
6. With the API running: `python -m tools.try_the_doors`. Every door should say `ok`.

## 3 · Three containers, with secrets

1. Fill the blanks in `docker-compose.yml`, `dashboard/app.py` and `simulator/send_readings.py`.
2. `docker compose down -v`, then `docker compose up --build`. Compose reads `.env` itself; the accounts file and the phones' keys are mounted as **secrets**, only into the services that need them.

## 4 · The second model

Open `notebooks/02_second_model.ipynb` (from the `notebooks/` folder), fill the blanks, and run every cell. It saves `models/second_model.joblib` with its fingerprint and `docs/results/trust_scorecard.md`.

## Never commit

`.env` and `secrets/` hold the signing keys, the phones' keys and the demo passwords. Both are in `.gitignore`. Check with `git status` before every commit. If one is ever pushed: run `python -m tools.create_users --reset` (new keys and passwords), and say so in your progress log.

## If something goes wrong

| You see | It means |
|---|---|
| `NameError: name '___' is not defined` | a blank is left in the file named in the error |
| `SECRET_KEY is missing` | run `python -m tools.create_users` (it writes `.env`) |
| `has no recorded fingerprint` / `does not match its recorded fingerprint` | run `python -m tools.fingerprint_model` (only if YOU changed the model) |
| `no accounts file at secrets/users.json` | run `python -m tools.create_users` |
| every API test fails with the same error | `app/auth.py` is not finished yet: the test accounts are made with your `hash_password` |
| the dashboard sends you back to the log-in page | your 15-minute log-in ran out: that is requirement 5 working |
| `429` when logging in | 5 wrong passwords: wait 15 minutes, or restart the API |
| compose says `required variable SECRET_KEY is missing` | run `python -m tools.create_users` in the project folder first |

All data is simulated for teaching. Passwords in this project are demo passwords for your own machine only.
