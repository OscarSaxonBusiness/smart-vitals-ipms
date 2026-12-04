# Threat model: Smart Vitals (Milestone 3)

Evidence comes from `pytest` (61 tests) and `docs/results/week10-doors.txt` (`python -m tools.try_the_doors`, 17 of 17 doors as expected). All data is simulated.

## 1 · What we protect

| Asset | Why it matters | Who may see or change it |
|---|---|---|
| Patients' readings, alerts and history | Health data: special category data under UK GDPR (Article 9) | Read: the patient's own clinician. Write: the patient's own phone. Nobody else, not even the admin |
| Per-patient limits and their audit log | A wrong limit silences or floods alerts | Change: only the patient's own clinician, with a reason; every change is kept with who, when, before and after |
| Accounts, passwords and tokens | Whoever holds them acts as that clinician or phone | Passwords: nobody (only salted PBKDF2 fingerprints are stored in `secrets/users.json`). Tokens: the person they were issued to, for 15 minutes |
| `SECRET_KEY`, `DASHBOARD_SECRET`, phone keys | With `SECRET_KEY` anyone can make a valid token for anyone | Only the services that need them: `.env` and compose secrets, never in Git or an image |
| The model files | A swapped model could hide every Critical | The API checks the SHA-256 of both the classifier (`models/improved_model.json`) and the anomaly detector (`models/anomaly_model.json`) before loading, and refuses to start if either differs |

## 2 · Data flows and trust boundaries

```mermaid
flowchart LR
  subgraph HOME["Patient's home: NOT under MedLink's control"]
    phone["Phone (app 1.4 / 2.0)"]
  end
  subgraph WARD["Clinician's device: NOT under MedLink's control"]
    browser["Browser"]
  end
  subgraph MEDLINK["MedLink's containers (trusted)"]
    dash["Dashboard :8080"] -->|"Bearer token"| api["API :8000"]
    api --> db[("SQLite volume: readings, alerts, limits, audit, access log")]
    model[["improved_model + anomaly_model (SHA-256 checked)"]] --> api
    secrets[["SECRET_KEY, users.json, phone keys"]] -.-> api
  end
  phone ==>|"TRUST BOUNDARY 1: phone key -> token; reading JSON"| api
  browser ==>|"TRUST BOUNDARY 2: password -> signed cookie"| dash
```

Every arrow that crosses into MedLink's containers is a trust boundary: the API trusts nothing it receives there until the token, the contract (adapter + schema check) and the sensor limits have been checked.

## 3 · STRIDE

| | Threat in Smart Vitals | Control | Evidence it works | Still open |
|---|---|---|---|---|
| **S**poofing | Anyone could claim to be a clinician with the `X-Clinician-ID` header (class project: 20 of 20 patients read) | Identity comes only from a token the API signed; passwords checked with PBKDF2 (600,000 rounds) | `test_no_token_no_entry`; doors: no token, only the Week 9 header, wrong password, token from another key: all 401 | A guessed or reused password still logs in: no MFA yet |
| **T**ampering | A phone sends readings for another patient; someone edits a token to say "clinician"; the model file is swapped | Phones may only `send` for their own patient; tokens are signed (an edit breaks the signature); model SHA-256 checked before loading | `test_phones_send_only_for_their_own_patient`; `test_api_refuses_a_swapped_model`; doors: P003's phone sends for P012: 403; edited token: 401 | Readings themselves are not signed by the sensor; HTTP not HTTPS inside Docker |
| **R**epudiation | A clinician loosens a limit and later denies it; nobody knows who tried to read what | Audit log of every limit change, with who (from the token, not the form), when, before, after and a required reason; access log of refusals | `test_audit_takes_who_from_the_token`; `test_refusals_are_logged`; dashboard patient page shows the audit log | Successful reads are not all logged; logs live in the same database an admin could edit |
| **I**nformation disclosure | Clinician C02 reads C01's patients; an admin browses vitals; secrets leak through Git | Ownership check on every patient route; admins see no vitals; `.env` and `secrets/` in `.gitignore` and `.dockerignore`; token payload holds no patient data | `test_admin_reads_the_access_log_but_no_vitals`; `test_secrets_stay_out_of_git_and_images`; doors: C02 reads P004, C02 lists C01's alerts, admin reads P004: all 403 | The SQLite file is not encrypted at rest |
| **D**enial of service | Password guessing; a flood of readings | 5 wrong passwords lock the account for 15 minutes; PBKDF2 makes each guess slow (~0.08 s) | `test_lockout_after_five_wrong_passwords`; doors: 6th wrong password: 429 | The lockout itself lets anyone lock a known user out; no rate limit on `/readings` |
| **E**levation of privilege | A clinician changes another clinician's patient's limits; a phone reads the access log | `can_access` checks role, then ownership; least privilege (anything not allowed is refused) | `test_who_may_do_what`; doors: C02 changes P004's limits: 403; phone reads access log: 403 | No separate "senior clinician" role to approve a loosened limit |

## 4 · The three risks that worry me most

1. **A stolen or guessed clinician password** (likely × severe): it opens five patients' full history and lets someone loosen limits so pages stop. MFA and single sign-on would cut the likelihood most.
2. **A wrongly loosened limit** (possible × severe): the audit log shows who and why, but only after harm. A second clinician should approve any limit wider than the textbook range, and the safety net (ADR 4) still pages the worst values unless a personal range covers them.
3. **Plain HTTP between services and to the browser** (possible in a real network × severe): tokens and vitals could be read on the wire. TLS everywhere before any pilot.

## 5 · Accepted for a prototype, needed before a pilot

| Accepted now (and why) | MedLink would need before real patients |
|---|---|
| HTTP inside one machine's Docker network: nothing leaves my laptop | TLS on every hop, certificates managed by MedLink IT |
| Passwords only, no MFA: four demo accounts | NHS single sign-on (NHS CIS2 smartcard / authenticator) |
| Tokens cannot be revoked for up to 15 minutes: short life limits the damage | A revocation list or server-side sessions; log-out that ends the token |
| SQLite on a volume, not encrypted: simulated data | An encrypted, backed-up managed database; keys in a secrets manager |
| One admin role; no approval step for limits | Roles agreed with MedLink; two-person approval to loosen a limit |
