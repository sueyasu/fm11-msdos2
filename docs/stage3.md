# Stage 3: HDD and RAM detection

> **開発履歴:** 本書は開発段階の設計・検証記録であり、現行仕様の
> 説明ではない。現行の利用方法とビルド手順は
> [README](../README.md) と [build.md](build.md) を参照。

The shared IO.SYS exposes physical 2D FDD0, 2HD FDD0 and one M2233B
HDD. Boot medium first: 2D boot A/B/C = 2D/2HD/HDD, 2HD boot =
2HD/2D/HDD, HDD boot = HDD/2D/2HD. Absent devices remain assigned
and report errors on access. The IPL passes AX=2 for HDD.
The same fixed resident slots and 256-byte DMA bounce buffer are used.
MDC transport uses binary LBA, DMA channel 2, SENSE model 09h,
and 256-byte single-sector transfers. Other models are rejected.

M2233B whole disk, no partition table: 315 cylinders * 4 heads *
32 sectors * 256 bytes = 10,321,920 bytes, 20,160 DOS 512-byte
logical sectors. LBA 0..1 contains IPL, LBA 2 onward the reserved
system copy, as with the floppy layout. FAT12 uses 8 logical sectors
per cluster (4096 bytes), 57 reserved sectors, two 8-sector FATs,
128 root entries, media F8h. Data starts at logical sector 81.
FAT12 is kept deliberately for DOS 2.11 compatibility. The raw
.img can be read as a whole-volume FAT image by suitable host tools.
Use a fresh image of this model, not an existing CP/M disk.
FORMAT/SYS and additional models remain future work.

Before SYSINIT, IO.SYS probes 8 KiB RAM boundaries starting at
64 KiB, checking 55h/AAh and a low-RAM alias anchor at 0000:0500.
Both original bytes are restored. The exclusive end paragraph
is passed to SYSINIT through MEMORY_SIZE. For 1 MiB the top 4 KiB
ROM overlay is excluded (FF00h). Assumes contiguous RAM in 8 KiB
increments, at least 128 KiB, like the CP/M-86 probe.
No upstream kernel/shell changes are necessary.

Build: make test-build; make boot-hdd (or make for all three media).
Configure M2233B and HDD boot in the emulator; use the 8088 or V20
configuration and the normal boot ROM. Test HDD boot, DIR, COPY/DEL,
cross-media copy in both directions, and RAM reporting (CHKDSK if
available or a DOS allocation probe). Test 128/256/512/1024 KiB
configurations. HDD boot, cross-media copying and CHKDSK RAM reporting have been confirmed in the emulator. The 128 KiB reset failure was resolved by the emulator worker-lifecycle fix (fm11-emulator 36c897e). Real hardware execution remains pending.
