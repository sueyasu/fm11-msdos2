# Source provenance and redistribution

The official Microsoft MS-DOS snapshot is MIT-licensed. Its original
license and the FM-11 project's LICENSE.FM11 must accompany distributed
source and binary packages.

## John Elliott reconstruction

Source: [John Elliott's DOS page](https://www.seasip.info/DOS/index.html),
[msdos211.zip](https://www.seasip.info/DOS/msdos211.zip), dated October 2018.
Archive supplied by the project maintainer. SHA-256:
`ed47b2725289c78fa32b6c96bc8c3cf7e3d929c6d51e118b581f35aa31a5a049`.

The four original files under third_party/elliott-msdos211 are byte-for-byte
copies of the archive entries; their Git blob hashes are:

| File | Bytes | Git blob SHA-1 |
|---|---:|---|
| IO.ASM | 3380 | `734d2e5707a52c37a47e25b6464db9f1c999c311` |
| IO2.ASM | 720 | `f104db8cf87bc1f101aa48522efcd3381543d78d` |
| COPYING.TXT | 1159 | `7b069951b870f693cc2f40c08401fd4ed1394812` |
| README.TXT | 1253 | `212e435762a1e6e0523cb5e4d8d28616082fbaec` |

Elliott's README identifies the work as a completion of the MIT-licensed
Microsoft release and identifies his contributions. COPYING.TXT supplies
the Microsoft MIT notice. Taken together these provide a reasonable
basis to treat the distributed reconstruction as MIT-licensed; the
notice does not separately name Elliott as a copyright holder or
explicitly grant a separate license for his contributions. Preserve both
documents and attribute the reconstruction to John Elliott. This is a
documented interpretation, not a legal opinion or a new permission grant.

The earlier PCjs IO2.ASM was byte-identical. Its IO.ASM also contained
extra key tables and public symbols; these are not carried forward.
Official upstream DOSMES.ASM already supplies ESCTAB/ESCFUNC and
OEMFunctionKey, which official STRIN.ASM calls. The Elliott module
contains its own CODE segment and trailing includes/END; the build
removes only these structural directives from the generated IO.ASM
fragment, retaining the existing STDIO wrapper and the FM-11 HLT
patches. No separate replacement key table is required. A fresh link
and guest console regression are required before release.

MASM 1.25 is downloaded as a build tool from a pinned neozeed/dos211
revision. Its redistribution permission has not been established.
Do not include MASM or the build/deps or build/core directories in
release archives. Use of an assembler does not by itself impose its
license on independently assembled output. LINK and EXE2BIN used
by this build come from Microsoft's MIT snapshot.

For binary distribution, provide LICENSE, LICENSE.FM11, the two
Elliott notices and this provenance document with the disk images.
A ZIP is not required: D88 assets and accompanying notices can be
published together in the same GitHub Release. Preserve the notices
when redistributing individual images. Do not ship proprietary FM-11
ROMs or unrelated historical binaries. Do not claim hardware
validation or a separate express license from Elliott that has not
been obtained.

## Optional SKK dictionary data

SKK-JISYO.S/M/L from https://github.com/skk-dev/dict, pinned at
0a164e6b990c5eb5b59eb7d8789f08865dc2f644, are GPL-2.0-or-later per
committers.md and their original headers. The conversion tool verifies Git blob hashes. Original upstream notices
are tracked under third_party/skk/; the build prefers verified vendored
sources there and falls back to build/skk/source/ when absent.
Converted SKK.DIC is GPL-2.0-or-later dictionary data, not covered by
LICENSE.FM11. The independent converter and FEP code remain under the
project license. When distributing SKK-enabled images, accompany them
with the exact original dictionaries, their notices, GPL v2 text and
conversion source (or otherwise meet the GPL source requirements).
GPLv2 section 3 permits equivalent access to corresponding source
from the same download location. The intended source delivery is the tagged repository archive, including
exact dictionary originals under third_party/skk/ and converter sources.
Run make vendor-skk and commit the three original files before tagging;
make check-vendored-skk verifies their exact hashes. Until then the
repository archive does not contain complete corresponding dictionary source. The default small test
fixture is independently authored; make japanese-skk is opt-in.

## JP-5C-2 single-kanji dictionary candidates

Mozc single_kanji.tsv is pinned at google/mozc commit
26a0f5ee9fafebf8524598194390d5510a51000c (blob
8b7ade983504022f457c3fe326e582b3ad50cda0). The repository LICENSE
(BSD-3-Clause, Copyright 2010-2018 Google Inc.) is downloaded and
verified alongside the source. Additional LICENSE terms scoped to
src/data/dictionary* do not name src/data/single_kanji/. Retain the
original notices and LICENSE.mozc with derived data distribution.
SKK-derived single-kanji data retain GPL-2.0-or-later. KANJIDIC2 is
CC BY-SA 4.0 (https://www.edrdg.org/edrdg/licence.html); preserve
attribution, license and modification notice if distributed. No
KANJIDIC2 non-reading metadata is incorporated in binary output except
that frequency/grade influence candidate order. Record snapshot date
and SHA256, retain the exact original source. Mozc and KANJIDIC2 remain comparison outputs only. The selected SKK-L
single-kanji derivative KANJI.DIC is now included in SKK-enabled images
where capacity permits and is GPL-2.0-or-later. The same source and
conversion requirements as SKK.DIC apply. The original test fixture
KANJI.DIC is independently authored.

The standard real dictionary build now acquires SKK-JISYO.L only; S/M
are optional manual or comparison inputs, not packaged word dictionaries.
Both real boot FD images contain the full L-derived KANJI.DIC, and the HDD
also contains the L-derived SKK.DIC. Preserve the pinned L source and
license notices for both derivatives.

Standalone SKK floppy images (`make skk-floppy`) derive their word
dictionaries from the pinned S, M and L source files. Preserve all three
exact source dictionaries, their original notices, GPL-2.0-or-later
terms and conversion source when distributing these dictionary images.

The MASM 1.10 and LINK 2.00 application-test image is a separate development
artifact using the original vendored upstream tools. Exclude that image,
all optional APP_DIR inputs, and the separately acquired MASM 1.25 from
normal release archives. See release.md for the release packaging checklist.

## Repository license inventory

| Component | License / status | Local notices |
|---|---|---|
| Microsoft DOS snapshot, including bundled tools | MIT | ../LICENSE, ../upstream/LICENSE |
| FM-11 code and converters | Project license | ../LICENSE.FM11 |
| John Elliott reconstruction | MIT interpretation; caveat above | ../third_party/elliott-msdos211/COPYING.TXT, README.TXT |
| SKK-JISYO.S/M/L and derived dictionary data | GPL-2.0-or-later | ../third_party/skk/committers.md, COPYING, original dictionary headers |
| MASM 1.25 | Redistribution permission unestablished; build-only, not vendored | provenance above |
| Mozc/KANJIDIC2 | Comparison-only, not used in shipped data | provenance above |

SKK notices are preserved verbatim from the pinned revision. The upstream
unicode-license.txt is retained for context; Unicode-licensed emoji/ivd
dictionaries are not used. COPYING contains the full GPL v2 license text
from Linux LICENSES/preferred/GPL-2.0 (blob ea8e93dc44bc462a2be34e484432cf2b9ec88527),
excluding the Linux-specific SPDX metadata. Original dictionary headers
must be retained unchanged. External host tools (Python, make, DOSBox,
NASM, Xvfb, xauth) are independently installed, not bundled. ROMs are
not bundled. Keep this inventory current when adding dependencies or data.
