"""Make the accounts and secrets for Smart Vitals (Week 10). Run it once, from the project folder:

    python -m tools.create_users            # first time: makes everything that is missing
    python -m tools.create_users --reset    # new passwords, phone keys and signing keys for everyone

It writes (all of them are in .gitignore and .dockerignore: they must never reach GitHub or an image):
  .env                       SECRET_KEY (signs tokens), DASHBOARD_SECRET (signs the dashboard's cookie),
                             SEED_PASSWORD (C01's demo password, so the simulator can set P004's and P012's limits)
  secrets/users.json         every account's role, salt and password fingerprint. NO passwords.
  secrets/device_keys.json   each patient's phone and its key (the phone's "password"), for the simulator
  secrets/demo_passwords.txt the clinicians' and the admin's passwords, for your demo. Keep it private.

Passwords are three random words (NCSC advice). Phone keys are 32 random characters.
"""
import json
import secrets
import sys
from pathlib import Path

from app.auth import new_account

ROOT = Path(__file__).resolve().parents[1]
WORDS = ("anchor apricot badger biscuit blossom canyon carpet cobalt copper cricket crumpet dolphin ember falcon fennel "
         "galaxy glacier hammock harbour hazel jigsaw kettle lantern lemon maple marble meadow nectar nutmeg orbit otter "
         "paddle parsnip pebble pigeon plum quarry raven ribbon saffron satchel sequin spindle teapot thimble tundra "
         "velvet violet walnut willow acorn bramble cactus dahlia ferry gravel heron igloo juniper kiwi lobster mango "
         "nettle oyster puffin quill rhubarb salmon tulip umbrella vapour wombat yacht zebra").split()
STAFF = {"C01": "clinician", "C02": "clinician", "C03": "clinician", "C04": "clinician", "A01": "admin"}


def three_words():
    return "-".join(secrets.choice(WORDS) for _ in range(3))


def update_env(path, values, reset):
    """Add the keys .env is missing (or replace them all with --reset); keep every other line as it is."""
    lines = path.read_text().splitlines() if path.exists() else []
    kept = [l for l in lines if not (reset and l.split("=", 1)[0].strip() in values)]
    have = {l.split("=", 1)[0].strip() for l in kept if "=" in l}
    added = [f"{k}={v}" for k, v in values.items() if k not in have]
    path.write_text("\n".join(kept + added) + "\n")
    return [a.split("=", 1)[0] for a in added]


def main(reset=False):
    folder = ROOT / "secrets"
    folder.mkdir(exist_ok=True)
    users_file, keys_file, demo_file = folder / "users.json", folder / "device_keys.json", folder / "demo_passwords.txt"
    if users_file.exists() and not reset:
        print(f"{users_file.relative_to(ROOT)} already exists: nothing changed. Use --reset for new passwords and keys.")
        added = update_env(ROOT / ".env", {"SECRET_KEY": secrets.token_hex(32), "DASHBOARD_SECRET": secrets.token_hex(32)}, False)
        if added:
            print("Added to .env:", ", ".join(added))
        return
    patients = json.loads((ROOT / "data" / "patients.json").read_text())
    passwords = {who: three_words() for who in STAFF}
    keys = {pid: secrets.token_urlsafe(24) for pid in patients}
    print("Making accounts (each password fingerprint takes a moment: that slowness is the point)...")
    try:
        accounts = {who: new_account(pw, STAFF[who]) for who, pw in passwords.items()}
    except NameError:
        print("TODO  finish hash_password in app/auth.py first (a ___ is left), then run this again")
        return
    accounts.update({pid: new_account(key, "device") for pid, key in keys.items()})
    users_file.write_text(json.dumps(accounts, indent=1))
    keys_file.write_text(json.dumps(keys, indent=1))
    demo_file.write_text("DEMO PASSWORDS for your own Smart Vitals. Never commit this file.\n"
                         + "".join(f"{who} ({STAFF[who]}): {pw}\n" for who, pw in passwords.items()))
    env = {"SECRET_KEY": secrets.token_hex(32), "DASHBOARD_SECRET": secrets.token_hex(32), "SEED_PASSWORD": passwords["C01"]}
    update_env(ROOT / ".env", env, True)
    print(f"Wrote {users_file.relative_to(ROOT)} ({len(accounts)} accounts: 4 clinicians, 1 admin, {len(keys)} phones),")
    print(f"      {keys_file.relative_to(ROOT)}, {demo_file.relative_to(ROOT)} and .env")
    print("\nLog in to the dashboard with one of these (they are also in secrets/demo_passwords.txt):")
    for who, pw in passwords.items():
        print(f"   {who}  {pw}")
    print("\nRestart the API (and docker compose) so it reads the new accounts.")


if __name__ == "__main__":
    main(reset="--reset" in sys.argv)
