# Stage 2: native 2HD floppy support

> **開発履歴:** 本書は開発段階の設計・検証記録であり、現行仕様の
> 説明ではない。現行の利用方法とビルド手順は
> [README](../README.md) と [build.md](build.md) を参照。

The same IO.SYS supports two units, physical 2D FDD0 and 2HD FDD0.
The IPL supplies AX=0 (2D) or AX=1 (2HD) at entry to IO.SYS.
DOS drive A: is the boot medium and B: is the other medium. This
keeps SYSINIT's default drive and COMMAND.COM load path on A:.
The arrangement is a provisional two-drive mapping; more units and HDD
can be added later. Unmounted media yield device I/O errors.

| Parameter | 2D | 2HD |
|---|---:|---:|
| Cylinders | 40 | 77 |
| Sides | 2 | 2 |
| Physical sectors per side | 16 | 26 |
| Physical sector bytes | 256 | 256 (C0/H0: 128 FM) |
| Logical sectors | 640 | 1989 |
| Logical sector bytes | 512 | 512 |
| Reserved logical sectors | 57 | 57 |
| FAT copies | 2 | 2 |
| FAT sectors per copy | 2 | 6 |
| Root entries | 64 | 64 |
| Sectors per cluster | 1 | 1 |

2HD C0/H0 contains four 128-byte IPL sectors followed by unused FM
sectors (3328 bytes total). The FAT12 volume starts at C0/H1/S1;
its logical boot sector is a duplicate of the IPL. IO.SYS and
MSDOS.SYS occupy the reserved area immediately after this logical
boot sector, so the IPL loads from C0/H1/S3. DOS logical sector N
maps to two physical 256-byte sectors, starting at index 2*N after
the FM side. RAW is a concatenation of actual sector payloads,
not a padded or directly mountable PC FAT image; for host FAT tools
extract the logical volume at offset 3328. D88 includes the mixed
sector sizes and density flags.

The 2HD FDC uses FD30..FD35 and DMA channel 1; the 2D FDC uses
FD18..FD1D and channel 0. Separate cylinder caches are maintained.
Both use single physical sector commands for compatibility with
the original emulator. The DMA bounce and resident layout are
unchanged. Build both images with make, or each with make boot-2d
and make boot-2hd. Host tests check geometry, FAT chains, reserved
payloads and D88 round trips. Emulator and hardware tests are pending.
