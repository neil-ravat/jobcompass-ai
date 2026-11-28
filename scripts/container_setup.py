"""Prepare private container-only credentials and optional genuine cache seed.

Never rotates an existing credential or modifies native configuration/data.
"""
import argparse
import json
import os
from pathlib import Path
import secrets
import shutil


def prepare(secret_dir, seed_dir, source=None):
    secret_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(secret_dir, 0o700)
    for role in ("admin", "migrate", "writer", "reader"):
        path = secret_dir / f"{role}_password"
        if not path.exists():
            with path.open("x") as stream:
                stream.write(secrets.token_urlsafe(36) + "\n")
        # File-backed Compose secrets retain host modes. The 0700 parent protects
        # host access; the read-only mounted file is readable by non-root UIDs.
        os.chmod(path, 0o444)
    seed_dir.mkdir(parents=True, exist_ok=True)
    if source:
        for filename in ("jobs.json", "himalayas-feed.json", "embeddings.json"):
            if (source / filename).is_file() and not (seed_dir / filename).exists():
                shutil.copy2(source / filename, seed_dir / filename)
                os.chmod(seed_dir / filename, 0o444)
        model = source / "models/models--Qdrant--all-MiniLM-L6-v2-onnx"
        target = seed_dir / "models" / model.name
        if model.is_dir() and not target.exists():
            shutil.copytree(model, target)
    return {"credentials_prepared": True, "seed_files": sorted(p.name for p in seed_dir.glob("*.json"))}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--secrets", type=Path, default=Path("data/container-secrets"))
    parser.add_argument("--seed", type=Path, default=Path("data/container-seed"))
    parser.add_argument("--seed-from", type=Path)
    args = parser.parse_args()
    print(json.dumps(prepare(args.secrets, args.seed, args.seed_from)))
