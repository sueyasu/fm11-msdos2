# SKK dictionary sources and notices

Upstream: https://github.com/skk-dev/dict
Revision: 0a164e6b990c5eb5b59eb7d8789f08865dc2f644

The S, M and L dictionaries are GPL-2.0-or-later, as specified in
committers.md. README.md, committers.md and unicode-license.txt are
unchanged upstream documents. COPYING is GPL version 2 in full.
The Unicode notice relates to upstream dictionaries not used here.

The original EUC-JP files SKK-JISYO.S, SKK-JISYO.M and SKK-JISYO.L
are tracked in Git without modification. Use `make vendor-skk` to
acquire missing originals.
The acquisition verifies their pinned Git blob hashes. Do not transcode.
Before tagging run `make check-vendored-skk` and ensure all three
files are committed. The corresponding conversion sources are
tools/mk_skk_dictionary.py and tools/mk_skk_floppy.py.

All three originals are included in the repository and its tagged
source archives. The build cache/downloader remains available for recovery.
