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
Check both 8088 and V20 where available. Guest execution is pending.

Next: larger contiguous transfers/HDD and caching only where useful,
then interrupt-driven console input. DOS buffering is already present;
avoid incoherent duplicate caches and unsafe delayed metadata writes.
