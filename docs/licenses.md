# Source provenance, licenses and redistribution

This document identifies the software and dictionary data used by MS-DOS
2.11 for FM-11. The repository contains components under different licenses;
neither the Microsoft MIT license nor the FM-11 MIT license replaces the
licenses of third-party data.

## Microsoft MS-DOS and standard utilities (MIT)

Copyright (c) Microsoft Corporation.

The source is the official [Microsoft MS-DOS repository](https://github.com/microsoft/MS-DOS),
the v2.0 directory at revision
[`2d04cacc5322951f187bb17e017c12920ac8ebe2`](https://github.com/microsoft/MS-DOS/tree/2d04cacc5322951f187bb17e017c12920ac8ebe2/v2.0).
The imported files are recorded with their original sizes and Git blob hashes
in [upstream-manifest.json](../upstream-manifest.json). The original files
under upstream/ are kept unchanged. Build-time adaptations are applied to
generated copies.

- License: [LICENSE](../LICENSE); original unmodified notice: [upstream/LICENSE](../upstream/LICENSE).
- MSDOS.SYS and COMMAND.COM are rebuilt from the Microsoft sources.
- IO.SYS includes the Microsoft SYSINIT code, FM-11-specific code and
  the relevant project adaptations. The reconstructed IO.ASM/IO2.ASM
  described below are used in rebuilding MSDOS.SYS.
- CHKDSK.COM is rebuilt from the Microsoft sources. EDLIN.COM, DEBUG.COM,
  MORE.COM, FC.EXE, FIND.EXE, SORT.EXE and EXE2BIN.EXE originate from
  the Microsoft snapshot. In Japanese images, all of those commands except
  EXE2BIN are rebuilt with Japanese-language/DBCS adaptations (CHKDSK also
  has a Japanese build). EXE2BIN remains the original Microsoft binary.
- LINK.EXE and the original MASM.EXE in upstream/bin are also from this
  snapshot. They are not included in the normal boot images.

Preserve Microsoft's copyright and MIT permission notice for the original
and modified software, including the distributed binaries.

## FM-11 project code (MIT)

Copyright (c) 2026 sueyasu. See [LICENSE.FM11](../LICENSE.FM11).

The FM-11 device drivers, IPLs, SYS.COM, FORMAT.COM, FDISK.COM, Japanese
FEP, independently authored romaji tables, conversion and image-building
scripts, and project-authored test code are covered by the project MIT
license. This does not relicense Microsoft code, Elliott's reconstruction,
or the dictionary data used by the FEP.

The FM-11 floppy IPL (fm11/ipl/ipl_floppy.asm) is adapted from
[sueyasu/fm11-cpm86](https://github.com/sueyasu/fm11-cpm86).
The MDC transport (fm11/io/mdc.inc) and RAM detection
(fm11/io/hardware.asm) also draw on that project's protocol and detection
scheme. Its project code is MIT-licensed, with the same copyright holder
and year: Copyright (c) 2026 sueyasu.
[Reference license](https://github.com/sueyasu/fm11-cpm86/blob/02ea32638ae3c7b05a0cd08b218c2cdca379b2af/LICENSE)
(verified at revision 02ea32638ae3c7b05a0cd08b218c2cdca379b2af;
this is the reference license revision, not a claim about the exact
historical source revision of each adaptation).
The full notice is already present in LICENSE.FM11. No CP/M CCP/BDOS
or CP/M standard command binaries are included in the MS-DOS images.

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

Local notices: [COPYING.TXT](../third_party/elliott-msdos211/COPYING.TXT)
and [README.TXT](../third_party/elliott-msdos211/README.TXT).
Only the original IO.ASM and IO2.ASM are imported from this archive.
The earlier PCjs fragments are not used in the current build.

## SKK dictionary data (GPL-2.0-or-later)

Source: [skk-dev/dict](https://github.com/skk-dev/dict), pinned at
[`0a164e6b990c5eb5b59eb7d8789f08865dc2f644`](https://github.com/skk-dev/dict/tree/0a164e6b990c5eb5b59eb7d8789f08865dc2f644).
Copyright and contributor notices are retained in the original dictionary
headers. The license of SKK-JISYO.S, SKK-JISYO.M and SKK-JISYO.L is
GNU GPL version 2 or later, as specified in
[committers.md](../third_party/skk/committers.md).
The original dictionaries are tracked without modification, with pinned
Git blob hashes:

| Original | Git blob SHA-1 |
|---|---|
| SKK-JISYO.S | `69938a41470e4e9afa5dc37f1e2b19135bc223f3` |
| SKK-JISYO.M | `cb99d3ddb9eaac006685dea6ffc18d6a99d64380` |
| SKK-JISYO.L | `87f846bd57174ed0968475c7015c520abf32558f` |

See [SKK source provenance](../third_party/skk/PROVENANCE.md),
[upstream README](../third_party/skk/README.md) and
[GPL version 2 full text](../third_party/skk/COPYING).
COPYING reproduces GPL v2 from Linux LICENSES/preferred/GPL-2.0
(blob ea8e93dc44bc462a2be34e484432cf2b9ec88527), without the Linux-specific
SPDX metadata. The upstream Unicode notice is retained for context;
Unicode-licensed emoji/ivd dictionaries are not used.

The project modifies the dictionary data by selecting supported readings
and candidates, converting EUC-JP to the supported Shift-JIS repertoire,
and encoding the result in FM11SKK2 binary format. Dictionary-only floppy
images additionally combine and prioritize entries from S/M/L and limit
the result to the disk capacity.

| Distributed data | Original input | Conversion source |
|---|---|---|
| KANJI.DIC (Japanese boot FD/HDD) | SKK-JISYO.L, single-kanji extraction | [mk_skk_dictionary.py](../tools/mk_skk_dictionary.py) |
| SKK.DIC (Japanese HDD; generated as SKKL.DIC) | SKK-JISYO.L | [mk_skk_dictionary.py](../tools/mk_skk_dictionary.py) |
| SKK.DIC (dictionary-only 2D/2HD FD) | SKK-JISYO.S/M/L | [mk_skk_dictionary.py](../tools/mk_skk_dictionary.py), [mk_skk_floppy.py](../tools/mk_skk_floppy.py) |

All these converted dictionaries remain GPL-2.0-or-later; the independent
FEP and converter code remain MIT. The small synthetic test dictionaries
are independently authored and not included in the real-dictionary release.
SKK application code (such as DDSKK) is not bundled.

For redistribution, preserve the original copyright and license notices,
GPL v2 text, and provide the exact corresponding source dictionaries and
conversion/build scripts. Identify the distributed data as modified by
this project and record the release revision/date with the notices.
For GitHub Releases the corresponding source is the source archive of
the same release tag, including all three original dictionaries and
conversion sources, made available from the same download location
(GPL v2 section 3). Do not rely on a link to an unrelated or moving
upstream branch.

## Build-only tools and comparison data (not in normal release images)

### MASM and host tools

MASM 1.25 is downloaded by tools/build_core.py from
[neozeed/dos211](https://github.com/neozeed/dos211/tree/07303a0fa9566a9e5dda371925c2bdb040478371),
revision `07303a0fa9566a9e5dda371925c2bdb040478371`,
tools/masm.exe (Git blob `71e2ee88e414e15770797e76c67d1c56592a9134`).
Redistribution permission for this separate executable has not been
established. Do not distribute it or build/deps and build/core.
Using an assembler does not by itself impose its license on independently
assembled output. LINK and EXE2BIN used by the build are from the Microsoft
MIT snapshot.

The application-test image uses the original upstream MASM 1.10 and LINK 2.00;
it is excluded from normal releases, as are arbitrary APP_DIR inputs.

Python, GNU make, DOSBox, NASM, Xvfb, xauth and Git are external host tools
installed separately, not bundled or linked into the guest software.
Their respective licenses apply to those tools themselves. If a future
package bundles them, review their redistribution requirements separately.
FM-11 ROMs and emulator binaries are not bundled in these disk images.

### Single-kanji dictionary comparison

Mozc single_kanji.tsv is pinned at
[google/mozc](https://github.com/google/mozc/tree/26a0f5ee9fafebf8524598194390d5510a51000c),
revision `26a0f5ee9fafebf8524598194390d5510a51000c` (blob
`8b7ade983504022f457c3fe326e582b3ad50cda0`).
Its repository LICENSE is BSD-3-Clause, Copyright 2010-2018 Google Inc.
The comparison tool downloads and verifies that notice alongside the
source. Additional LICENSE terms scoped to src/data/dictionary* do not
name src/data/single_kanji/. Retain applicable notices if distributing
derived comparison data.

KANJIDIC2 is published by the Electronic Dictionary Research and Development
Group (EDRDG) under CC BY-SA 4.0; see [EDRDG licence](https://www.edrdg.org/edrdg/licence.html).
Preserve attribution, license and modification notice and record the exact
source snapshot if distributing derived comparison data.

Neither Mozc nor KANJIDIC2 is used in the selected SKK-derived release
dictionary. Their data, comparison outputs and tools downloaded for
comparison are not included in normal release images.

## License inventory and release notices

| Component | License / status | Local notices |
|---|---|---|
| Microsoft DOS and standard utilities | MIT | [LICENSE](../LICENSE), [upstream/LICENSE](../upstream/LICENSE) |
| FM-11 code, CP/M-86 project adaptations, converters | MIT | [LICENSE.FM11](../LICENSE.FM11) |
| John Elliott reconstruction | MIT interpretation; caveat above | [COPYING.TXT](../third_party/elliott-msdos211/COPYING.TXT), [README.TXT](../third_party/elliott-msdos211/README.TXT) |
| SKK original and converted dictionaries | GPL-2.0-or-later | [third_party/skk/](../third_party/skk/) |
| Separately downloaded MASM 1.25 | Redistribution permission unestablished | Build-only provenance above |
| Host build tools | Respective upstream licenses | Installed separately, not bundled |
| Mozc / KANJIDIC2 | BSD-3-Clause / CC BY-SA 4.0; comparison only | Comparison provenance above |

For distribution of disk images, provide the applicable full copyright
and permission notices, this document, and corresponding source as
described above. A separate ZIP containing the D88 files is not required;
D88 assets and notices may be provided together in the same GitHub Release.
Preserve applicable notices when redistributing individual images.
See [release checklist](release.md). Do not include development artifacts,
proprietary ROMs or the separate MASM 1.25 executable in normal releases.
