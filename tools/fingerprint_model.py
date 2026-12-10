"""Record a model file's SHA-256 fingerprint in its model card (Week 10). The API refuses to load a model that does not match.

    python -m tools.fingerprint_model                              # models/first_model.joblib
    python -m tools.fingerprint_model models/second_model.joblib

Run it again every time you retrain and save a model on purpose, then commit the .json with the model.
The card sits next to the model, so someone who can swap the model could also edit the card. For more protection,
pin the fingerprint where that person cannot write: MODEL_SHA256 in the API's environment (see docker-compose.yml).
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main(path):
    path = Path(path)
    card = path.with_suffix(".json")
    info = json.loads(card.read_text())
    info["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    card.write_text(json.dumps(info, indent=2))
    print(f"{path.name}: sha256 {info['sha256']}")
    print(f"Written into {card.relative_to(ROOT) if card.is_relative_to(ROOT) else card}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ROOT / "models" / "first_model.joblib")
