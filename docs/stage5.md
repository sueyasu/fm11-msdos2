# Stage 5: I/O optimization

Stage 4 accepted: SYS in all six cross-media directions, FORMAT and
FORMAT /S in fast and timed modes (target image mounted).

## Stage 5-A: floppy multi-sector DMA

The DOS block driver sends one 512-byte logical sector as a single
WD179x multi-sector read (90h) or write (B0h), using a 512-byte
bank-0 DMA bounce buffer at physical 02000h and 8237 count 01FFh.
The resident ABI adds two entries at 0580:0031 and 0580:0035;
all previous entries are unchanged.

Both geometries have an even number of physical sectors per side
(16 or 26), and the logical-to-physical starting LBA is always even.
Consequently no pair crosses a side boundary. The 2HD mapping skips
the entire C0/H0 boot side. The odd-LBA and media guards prevent
misuse. Existing CF error/retry logic and DOS completed-sector counts
are retained; each failed logical write can still be partially applied.
No write-back cache is introduced. HDD remains single-sector, and
the IPL, 128-byte boot-side SYS writes and WRITE TRACK remain unchanged.

Acceptance: build, boot all three media at 128 KiB, COPY files in
all six cross-media directions, compare data (including files spanning
multiple tracks), CHKDSK, SYS, FORMAT /S, and repeat with timed FDD.
Check both 8088 and V20 where available. User confirmed all Stage 5-A acceptance checks passed.

Next: larger contiguous transfers/HDD and caching only where useful,
then interrupt-driven console input. DOS buffering is already present;
avoid incoherent duplicate caches and unsafe delayed metadata writes.

## Stage 5-B: bounded contiguous DMA runs

DOS block requests are split into at most eight logical sectors (4096 bytes)
per DMA operation, clipped at each floppy side boundary (8 or 13 logical
sectors per side). HDD binary LBA requests use MDC byte lengths up to 4096
and 8237 channel 2. The fixed bounce buffer occupies physical 02000h..02FFFh,
below the initial stack at 03F00h and IO.SYS at 04000h. No extra DOS RAM
is reserved. Prior hardware entry offsets, boot IPLs and FORMAT remain
unchanged. Resident code checks media, LBA alignment, run size and span.
DOS counts only wholly successful runs; a failed write may partially
modify a run. Existing retry behavior is retained; no deferred writes.

Acceptance: boot 2D/2HD/HDD, copy and compare files larger than 4 KiB and
crossing sides, CHKDSK, SYS and FORMAT /S, both fast and timed modes.
User confirmed file reads and writes with Stage 5-B.

## Fixed nine-unit assignment (before cache optimization)

A-D: 2D 0-3; E-H: 2HD 0-3; I: M2233B. SYSINIT's DEFAULT_DRIVE is
one-based (1,5,9), so CONFIG.SYS and COMMAND.COM are resolved on the
boot volume. IPLs remain unchanged and boot from physical drive 0.
The block driver declares nine units, with fixed BPBs. The run entry
DL is now the DOS unit; physical controller = unit / 4, drive = unit % 4.
FDC track register is rewritten from eight independent position slots.
SYS/FORMAT use the fixed unit; 2HD boot-side writes explicitly select
the target physical drive. New SYS2/FMT2 signatures reject old resident
transport rather than interpreting a new utility's target incorrectly.
Rebuild and replace IO.SYS, SYS.COM and FORMAT.COM together.
No dynamic renumbering or automatic mount detection. Test every drive,
boot A/E/I, SYS and FORMAT /S on nonzero floppy drives, and absent media.
User confirmed the fixed drive assignment and Stage 5-B file I/O.

## Stage 5-C: native DOS sector buffer tuning

The upstream SYSINIT default is two buffers. BUF.ASM already keys cached
sectors by logical drive and sector, moves recently accessed buffers to
the tail of the queue, writes dirty buffers before reuse, and supports
flush and invalidation. DISK.ASM also coordinates buffered sectors with
bulk transfers. A second cache in IO.SYS would have to coordinate all
these paths, INT 25h/26h, FORMAT and media changes, and would consume
additional RAM. Do not add it without measured evidence of need.

HWINIT sets SYSINIT's exported BUFFERS byte after RAM detection and
before CONFIG.SYS processing: 8 buffers below 256 KiB, 16 otherwise.
CONFIG.SYS BUFFERS=1..99 overrides the default using the existing parser.
The upstream source is unchanged. Each DOS buffer consists of 512 bytes
plus 16 bytes of metadata; additional paragraph rounding may apply.
Compared with two buffers, the nominal RAM cost is 3168 or 7392 bytes.
No new cache, altered flush semantics or asynchronous write-back is
introduced. Existing floppy media check reports unknown; this change
is not a new media-change detector. Finish guest writes before swapping
media; HDD changes require Reset. FORMAT continues to use DOS disk reset
and direct I/O as before.

Acceptance: compare CHKDSK total/free RAM at 128 and 256 KiB, verify
CONFIG.SYS BUFFERS=2 and BUFFERS=16 override defaults after reboot, repeat
COPY/DIR/CHKDSK and FORMAT /S on test media. Measure repeated directory
and file operations in timed mode if desired; no speedup is guaranteed.
Build and guest validation pending. No additional cache implementation
is planned for Stage 5-C unless measurements justify it.

### Standard external utilities

Ship the pinned Microsoft MIT-licensed 2.x binaries EDLIN, DEBUG, MORE,
FC, FIND, SORT and EXE2BIN unchanged in all generated images. Their
version checks accept DOS 2.11. These binaries are not rebuilt from the
possibly different source revisions in the upstream snapshot. Guest
compatibility is pending; exclude DISKCOPY, RECOVER and PRINT until their
geometry/interrupt/device assumptions are validated. Keep native SYS and
FORMAT and the rebuilt CHKDSK. No changes to the system transfer contract.
