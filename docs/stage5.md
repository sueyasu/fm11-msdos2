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
Guest build and execution pending.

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
Build and guest verification pending.
