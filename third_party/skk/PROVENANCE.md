# SKK dictionary sources and notices

Upstream: https://github.com/skk-dev/dict
Revision: 0a164e6b990c5eb5b59eb7d8789f08865dc2f644

The S, M and L dictionaries are GPL-2.0-or-later, as specified in
committers.md. README.md, committers.md and unicode-license.txt are
unchanged upstream documents. COPYING is GPL version 2 in full.
The Unicode notice relates to upstream dictionaries not used here.

Acquire the original EUC-JP files with `make vendor-skk`; then track
SKK-JISYO.S, SKK-JISYO.M and SKK-JISYO.L in Git without modification.
The acquisition verifies their pinned Git blob hashes. Do not transcode.
Before tagging run `make check-vendored-skk` and ensure all three
files are committed. The corresponding conversion sources are
tools/mk_skk_dictionary.py and tools/mk_skk_floppy.py.

Originals are not yet committed at the time this document is added;
the existing build cache/downloader remains available.
