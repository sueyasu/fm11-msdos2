#!/usr/bin/env python3
"""Acquire byte-exact pinned SKK sources for Git tracking; verify notices."""
import argparse
from pathlib import Path
from mk_skk_dictionary import VENDORED_SOURCE, BLOBS, load_source, git_blob

NOTICES = {
    "README.md": "3a156a0e1f2aa6658a553f0ee5e6750ae3889066",
    "committers.md": "2ba36aef75d9812143687e3fd609e3b449a469ce",
    "unicode-license.txt": "500dbd5463e43403fa163a8095828e7f6c1539c6",
}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--download", action="store_true")
    p.add_argument("--require-sources", action="store_true")
    a=p.parse_args()
    for name, sha in NOTICES.items():
        if git_blob((VENDORED_SOURCE/name).read_bytes())!=sha:
            raise ValueError("SKK notice hash mismatch: "+name)
    if not (VENDORED_SOURCE/"COPYING").is_file():
        raise ValueError("Missing GPL v2 license")
    for size in BLOBS:
        path=VENDORED_SOURCE/("SKK-JISYO."+size)
        if a.download or a.require_sources or path.exists():
            raw=load_source(VENDORED_SOURCE,size,download=a.download)
            print(f"PASS {path.name}: {len(raw)} bytes, {BLOBS[size]}")
        else:
            print(f"Not vendored yet: {path.name} (make vendor-skk)")
    print("PASS SKK notices")

if __name__=="__main__":
    main()
