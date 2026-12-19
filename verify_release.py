"""Read-only verification of the packaged release files (no CEC downloads)."""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    manifest = json.loads((ROOT / "FILE_MANIFEST.json").read_text(encoding="utf-8"))
    errors = []
    for item in manifest:
        p = ROOT / item["path"]
        if not p.is_file():
            errors.append(f"Missing: {item['path']}")
        elif p.stat().st_size != item["bytes"] or digest(p) != item["sha256"]:
            errors.append(f"Checksum mismatch: {item['path']}")
    if errors:
        print("\n".join(errors), file=sys.stderr)
        raise SystemExit(1)
    print(f"Verified {len(manifest)} files against SHA-256 manifest.")
    print("Checksum verification establishes file integrity, not scientific validity.")


if __name__ == "__main__":
    main()
