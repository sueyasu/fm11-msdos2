#!/usr/bin/env python3
"""Import the pinned Microsoft MS-DOS v2.0 snapshot without changing any bytes.

Requires Git and network access to the public upstream. Safe to rerun:
existing files must match the pinned originals; local edits are never replaced.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "upstream-manifest.json"

def git(*args, cwd=None):
    return subprocess.check_output(["git", *args], cwd=cwd)

def blob_sha(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify local files without network access")
    args = parser.parse_args()
    manifest = json.loads(MANIFEST.read_text())
    files = manifest["files"]
    def target(entry):
        return ROOT / "upstream" / entry["path"]
    def verify(entry, data):
        if len(data) != entry["size"] or blob_sha(data) != entry["sha"]:
            raise SystemExit("Upstream blob mismatch: " + entry["path"])
    # Check all existing files before creating anything.
    for entry in files:
        p = target(entry)
        if p.exists():
            verify(entry, p.read_bytes())
        elif args.check:
            raise SystemExit("Missing file: " + str(p.relative_to(ROOT)))
    if not args.check:
        with tempfile.TemporaryDirectory(prefix="msdos2-upstream-") as tmp:
            git("init", "-q", cwd=tmp)
            git("fetch", "--depth=1", manifest["repository"], manifest["commit"], cwd=tmp)
            if git("rev-parse", "FETCH_HEAD", cwd=tmp).decode().strip() != manifest["commit"]:
                raise SystemExit("Unexpected upstream revision")
            for entry in files:
                path = entry["path"]
                p = target(entry)
                src = path if path == "LICENSE" else "v2.0/" + path
                data = git("show", manifest["commit"] + ":" + src, cwd=tmp)
                verify(entry, data)
                if not p.exists():
                    p.parent.mkdir(parents=True, exist_ok=True)
                    with p.open("xb") as out:
                        out.write(data)
    for entry in files:
        verify(entry, target(entry).read_bytes())
    print(f"Verified {len(files)} upstream files at {manifest['commit']}")

if __name__ == "__main__":
    main()
