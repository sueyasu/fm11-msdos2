# Core build (Linux)

The first target is the Microsoft-style DOS 2.11 kernel and command interpreter,
not a bootable FM-11 image. The original snapshot is immutable.

On Ubuntu 24.04:

    sudo apt install python3 make dosbox xvfb xauth
    make core

The build runs original Microsoft MASM 1.25 (from neozeed/dos211, pinned revision
07303a0fa9566a9e5dda371925c2bdb040478371), LINK 2.00 and EXE2BIN in DOSBox. Dependencies are downloaded into
build/deps with pinned Git blob hashes. No DOS installation is required.
The missing kernel IO.ASM and IO2.ASM are John Elliott reconstructions from
his October 2018 msdos211.zip, vendored unchanged with its COPYING.TXT and
README.TXT. The archive and original blob hashes are recorded in licenses.md.
The build verifies the originals and adapts only generated copies; no PCjs
source download is needed.

Generated sources, logs, objects and map files are under build/core.
Successful output is build/system/MSDOS.SYS and build/system/COMMAND.COM.
The original DOSLINK and COMLINK determine object ordering. OEM switches,
2.11 includes, ISSPEC alias, trailing source padding and missing STDIO
includes are adjusted only in the generated copy. The WAIT constant is renamed
DWAIT, matching neozeed/dos211. The MASM 1.25 executable is fetched separately;
its redistribution terms are not established.

References:
- https://github.com/neozeed/dos211/tree/07303a0fa9566a9e5dda371925c2bdb040478371
- https://www.os2museum.com/wp/dos-2-11-from-scratch/
- https://www.pcjs.org/blog/2018/11/21/
- https://www.seasip.info/DOS/index.html

The original 2.0 binaries under upstream/bin are not substituted for the
rebuilt 2.11 binaries. Runtime testing and FM-11 IO.SYS/IPL remain separate.

## Incremental builds

`make boot-2d`, `make boot-2hd`, `make boot-hdd` or `make` reuses existing DOS kernel and shell binaries
unless their build inputs have changed or required outputs are missing.
Changes under `fm11/io/` rebuild IO.SYS and the disk images, without
reassembling MSDOS.SYS or COMMAND.COM. Changes to the IPL or image builder
only rebuild the affected boot artifacts. GNU make 4.3 or newer is required
for grouped output targets (available on Ubuntu 24.04).

Use `make core` to build or update just the DOS kernel and shell,
`make io` to build or update IO.SYS, and `make rebuild-core` to force
reassembly of the kernel and shell. `make clean && make` rebuilds all
components. `make prepare` explicitly regenerates the core work directory.

## Link validation

The build checks LINK's ERRORLEVEL and requires a map for each linked
MSDOS, COMMAND and IO image. An `Unresolved Externals:` section is fatal,
even if LINK produces an EXE and EXE2BIN succeeds. Both core binaries
are validated before either is published in build/system. A missing or
malformed map also fails validation. No STACK segment warnings are not
fatal for these flat binaries. The original MAP and LOG files remain in
the work directories for investigation. A failed build must not be used
to generate a new boot image; previously generated disk images may
still exist and are not evidence of a successful current build.

Run `make test-build` for the host-side linker map validation tests.

Source preparation also normalizes the four CR/8Ah line endings in the
original TDATA.ASM before ordinary CR/LF conversion. This preserves the
COPIED_PRE definition and other affected lines without modifying the
upstream snapshot or message contents. Other high-bit bytes are preserved.

## CHKDSK utility

`make chkdsk` builds CHKDSK, CHKPROC and CHKMES in the original documented
link order, using the prepared 2.11 DOSSYM and existing tools. Its workdir
is build/chkdsk; it publishes build/system/CHKDSK.COM only after LINK map
and MZ/COM validation. No core rebuild is needed if the prepared core
outputs are current. All boot targets include the utility as a normal
FAT12 root file, not in the reserved boot payload. Existing image files
are regenerated when the utility changes; preserve any modified disks
before running make. The image generator's --chkdsk option is optional
for direct invocations.

## Final image verification

After make, run make verify-images on freshly generated, unmodified images.
This read-only check compares all three boot volumes against the actual
build/system binaries and IPLs, checks FAT chains and D88/raw equality,
and prints SHA256 for all five image files. It does not rebuild images
or substitute for guest execution. A modified guest disk is not expected
to pass this fresh-image check.

## Japanese IO.SYS packing

The on-disk IO.SYS remains 8192 bytes. The Japanese build compresses
the complete linked CODE, SYSINITSEG and NASM hardware binary together.
An optimal LZSS token parser tries 11-, 12- and 13-bit distances and
selects the smallest stream; the 8088 wrapper is assembled for that
format. The linker map determines the paragraph boundary; segment
fixups to CODE still resolve to 0400h, while SYSINITSEG resolves to
temporary RAM. The wrapper executes at 0E00:0000 and expands directly
from the loaded IO.SYS into 0B00:0000. After decoding, it restores
resident CODE at 0400:0000 and hardware at 0580:0000 before HWINIT.
SYSINIT remains in scratch and performs its existing relocation.
DOS stays at 0600h, and the IPL, reserved sectors, SYS and FORMAT
layouts are unchanged. English/diagnostic IO.SYS are not packed.
The resident driver limit remains 6144 bytes, hardware 2048 bytes,
total expanded scratch 12288 bytes, packed file 8192 bytes. Build checks
all bounds and an independent decompression round trip. It reports
resident, transient, hardware, packed size, bootstrap and free bytes.
