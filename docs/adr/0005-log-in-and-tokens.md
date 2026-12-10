# ADR 5: Signed, short-lived tokens for every request; least privilege by role

**Status:** accepted
**Date:** 30 Nov 2026

## Context
R5 and R7. Before log-in was added, anyone could read any patient by sending the header `X-Clinician-ID: C01`: the API trusted whatever the client said. The DPO and IT security lead want to see that nobody reads a patient without logging in, clinicians see only their own patients, and a phone sends only for its own patient.

## Options considered
1. **Keep the header, check it in the dashboard only:** easy, but the API is still open to anyone who can reach it.
2. **Server-side sessions** (a random session ID, looked up in the database on every request): easy to revoke, but every service needs the session store.
3. **Signed tokens (JWT, HS256), 15 minutes, checked by the API on every request**, with roles (clinician, device, admin) and ownership checks.

## Decision
Option 3 (`app/auth.py`): passwords stored only as PBKDF2-SHA256 fingerprints with 600,000 rounds and a salt each; tokens signed with `SECRET_KEY` from `.env` (never in Git or an image); `can_access` checks role, then ownership; admins see the access log but no vitals; 5 wrong passwords lock an account for 15 minutes; every refusal is written to the access log.

## Evidence
- `python -m tools.try_the_doors` against the running API: **17 of 17 doors** behave as they should (`docs/results/week10-doors.txt`): no token, the old header, an edited token, a token signed with another key, an expired token: all 401; another clinician's patient, another phone's patient, admin reading vitals: all 403.
- 61 automatic tests pass, including 16 log-in and security tests.

## Consequences
- **Better:** identity comes only from a token the API signed; least privilege by default; an audit trail of refusals.
- **Worse:** a token cannot be withdrawn before it expires (up to 15 minutes); the lockout lets anyone who knows a username lock its owner out; traffic is still plain HTTP inside Docker; no multi-factor authentication. All are in the threat model as "needed before a pilot".
