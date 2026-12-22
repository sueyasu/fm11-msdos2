# Stage 5: I/O optimization

> **開発履歴:** 本書は開発段階の設計・検証記録であり、現行仕様の
> 説明ではない。現行の利用方法とビルド手順は
> [README](../README.md) と [build.md](build.md) を参照。

Stage 4 accepted: SYS in all six cross-media directions, FORMAT and
FORMAT /S in fast and timed modes (target image mounted).

> Historical implementation notes: floppy multi-record DMA was subsequently
> replaced with single-sector DMA for hardware safety and compatibility.
> The 512-byte DOS API, bounded runs and bounce buffer remain unchanged;
> each native 256-byte sector now uses its own DMA setup and FDC command,
> with retries per sector. The 128-byte boot-side writes, WRITE TRACK
> formatting and MDC HDD transport remain separate.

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
User confirmed EDLIN-created CONFIG.SYS, boot and RAM configurations.
Stage 5-C accepted. No additional cache implementation
is planned for Stage 5-C unless measurements justify it.

### Standard external utilities

Ship the pinned Microsoft MIT-licensed 2.x binaries EDLIN, DEBUG, MORE,
FC, FIND, SORT and EXE2BIN unchanged in all generated images. Their
version checks accept DOS 2.11. These binaries are not rebuilt from the
possibly different source revisions in the upstream snapshot. Guest
compatibility is pending; exclude DISKCOPY, RECOVER and PRINT until their
geometry/interrupt/device assumptions are validated. Keep native SYS and
FORMAT and the rebuilt CHKDSK. No changes to the system transfer contract.

## Stage 5-D: interrupt-driven CON/AUX

Cold boot installs PIC IRQ3/INT 0Bh SUB EVENT and IRQ4/INT 0Ch USART
receive handlers; FD02 enables RxRDY only. Local notification uses
subcommands 0Eh/0Fh (clear flag 8, set flag 12). If notification setup
fails, retain local INKEY2 polling. Acknowledge SUB EVENT via FD04 before
specific EOI; serial drains RxRDY before EOI. Separate 64-byte rings
(63 usable), drop newest on overflow; existing peek byte remains valid
until consumed. No DOS calls from ISR. Output paths remain unchanged.

DOS blocking input is not simply device command 4: the kernel polls
input status in CON/AUX/raw/pause loops. Build-time patches to IO.ASM,
MISC.ASM, CTRLC.ASM and STDIO.ASM add a far wait gateway at 0400:0003.
Only the actual native CON/AUX device headers are accepted, not redirected
files or other devices. Status calls, including INT 21h AH=06h nonblocking,
AH=0Bh and Ctrl-C checks, never sleep. Recheck cached byte and FIFO with
CLI, then STI/HLT, restore original FLAGS. Existing spooler calls remain;
without periodic interrupts TSRs that require continuous idle callbacks
may not run while halted. No PRINT support is claimed. Upstream originals
are untouched. Native cooked ordinary characters only; extended PF events
are ignored as in the CP/M-86 interrupt path. Real hardware unverified.

Acceptance: boot all media, type at prompts, EDLIN and Ctrl-C/Ctrl-S,
redirected input and nonblocking console reads, AUX receive via serial,
burst input, reset, compare idle CPU load. Build and guest validation pending.

The build also expands the three DOS working stacks from 160 to 256
bytes to allow hardware interrupt frames on top of existing call chains.

### Stage 5-D startup regression isolation

The first combined IRQ/kernel change failed after the DOS banner. Guest
registers CS:IP=0600:1475, BP=2BB5, DX=6656; supplied binary disassembles
1475 to XCHG AX,DX in SETREAD/SETCALLHEAD, not HLT. The disk request LBA
is outside all supported volumes. Root cause is not yet established.
Restore the Stage 5-C kernel build recipe exactly (including original
stack sizes), retain IRQ FIFO input, and install IRQ handlers from RE_INIT
after DOSINIT instead of HWINIT. Direct blocking device reads still use
WAITFIFO. The kernel wait gateway remains present but unused. DOS status
polling loops are temporarily unchanged; idle CPU load reduction is not
yet accepted. Rebuild all images and verify startup before restoring
kernel wait optimization independently.

### Confirmed BPB relocation failure

User supplied IO.MAP, FM11IO.LST and IO.SYS from 7267673. LINK reports
"Fixup offset exceeds field width in FM11IO.OBJ(A) near 012D". The
listing places BPB/BPBHD/BPBHDD at 00F5/0102/010F. Actual BPBTAB
at 011C has four 00F5, four 0002, and one 010F words. Expected four
0102 entries were truncated. Replace DUP(OFFSET ...) with individual
word fixups and move the FIFO behind the BPB table. Reject fixup errors
in build map validation. Kernel wait changes remain deferred until
boot and IRQ input are verified. The earlier failure is consistent with
this bug, but its binary was not independently checked for the same
corruption. Build and runtime verification pending.

### Restore kernel blocking waits

User confirmed boot and keyboard input after BPB fix 4739b43. Restore
blocking wait patches and 256-byte DOS working stacks. Keep RE_INIT
IRQ setup and explicit BPB word fixups unchanged. Link map validation
continues to reject invalid fixups. Runtime and idle-load acceptance pending.

### Acceptance

User accepted Stage 5-D on 2026-12-06. Prompt idle load measured 8.59%
after kernel HLT and 2.00% after emulator PTM optimization (2ab08ba).
Intermittent emulator reset black screen could not be reproduced again;
collect regs before reset if it recurs. Remaining final acceptance
coverage is tracked in validation.md rather than claiming every test passed.
