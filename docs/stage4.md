# Stage 4: FORMAT and SYS

> **開発履歴:** 本書は開発段階の設計・検証記録であり、現行仕様の
> 説明ではない。現行の利用方法とビルド手順は
> [README](../README.md) と [build.md](build.md) を参照。

The Stage 3 emulator acceptance checks passed. The OEM disk layout
requires more than the upstream MSVER SYS file-copy implementation.

## System transfer contract

A target must use the native FM-11 FAT12 geometry: 512-byte logical
sectors, 57 reserved sectors, two FATs, and the medium-specific BPB.
The IPL occupies logical sector 0; IO.SYS occupies sectors 1..16 and
MSDOS.SYS occupies sectors 17..56 (zero padded). The FAT copies of
IO.SYS and MSDOS.SYS must match these reserved copies. COMMAND.COM
must also be available in the target root for standalone boot.

2HD additionally requires the IPL on physical C0/H0, which is outside
the DOS logical address space. Do not copy a source IPL between different
media. Embed or otherwise supply the target-specific IPL and validate
its BPB. The 2HD physical boot side requires an explicit OEM operation.

Drive numbers are now fixed: A-D = 2D drives 0-3, E-H = 2HD drives
0-3, I = HDD. Both floppy formats use F9h. SYS validates the BPB
against the fixed target geometry. See docs/stage5.md.

## Implementation order

1. SYS: validate target geometry, read source system files, transfer the
   root files and reserved system payload, and install target IPL last.
   Check every DOS and raw-I/O return status. Reject same-drive transfer
   until disk swapping is implemented safely.
2. FORMAT: provide OEM geometry and physical floppy track formatting;
   initialize FATs and root directory, explicitly confirm destructive
   operations. HDD initialization is logical, not a low-level format.
3. FORMAT /S: reuse the SYS transfer path. Test boot from each newly
   prepared medium, including cross-media transfers and 128 KiB RAM.
4. Validate error handling for absent/write-protected media and ensure
   DOS buffers cannot later overwrite raw metadata writes.

Do not modify upstream originals. Build FM-11 utilities separately
and include them in the generated images once implemented.

Stage 4-A: native SYS.COM is built by make sys and included in all boot images.
Run SYS drive: (A: through I:) from the source drive. Only existing native FAT12
volumes are supported; blank media must await FORMAT. Confirm Y to
replace the target system files and boot area. Existing other files
are retained. A failed transfer is not transactional; retry after
correcting the error. The 2HD physical IPL uses the FM11SYS2 resident
hardware entry, so boot the updated IO.SYS before running SYS.
Guest build and all six cross-media SYS transfers passed.

## Stage 4-B: FORMAT

The six SYS cross-media transfer directions were confirmed in the emulator.
`make format` builds FORMAT.COM; all boot images include it. `FORMAT drive:` (A: through I:) initializes a data volume; add `/S` to transfer the current
root's IO.SYS, MSDOS.SYS and COMMAND.COM through the shared SYS code.
The actual boot drive and current drive are protected, and an explicit Y
confirmation is required. Use expendable mounted images.

Floppies: WD179x WRITE TRACK with 40x2x16 or 77x2x26 geometry, E5 fill,
128-byte FM sectors on the first 2HD side, DMA-safe alternate buffers.
HDD: M2233B logical initialization only; data clusters are not wiped.
Both FATs and root directory are initialized; reserved system sectors
are cleared. Non-system format installs a BPB with a nonbootable halt
stub, including the separate 2HD boot side. `/S` installs the proper IPL
last. DOS buffers are flushed and invalidated before and after formatting.
Abort on detected I/O failure; no bad-cluster recovery, full surface
verification, label option, or rollback yet. FORMAT and FORMAT /S passed
in fast and timed modes after mounting the target image. Stage 4 accepted.
An initial timed failure (phase 02, FFh) was due to an unmounted target.

### WRITE TRACK failure diagnostics

C/H, phase and status are hexadecimal. Phase 01 = invalid DMA buffer or
media, 02 = initial idle wait, 03 = RESTORE, 04 = SEEK, 05 = WRITE TRACK
poll timeout, 06 = FDC command error, 07 = DMA terminal count missing
(status is the original 8237 status byte for phase 07). Other phases
report the last FDC status (01 has no FDC status). Rebuild IO.SYS and
FORMAT.COM together. No timeout extension or retry policy change.
