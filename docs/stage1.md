# Stage 1: 2D boot design

> **開発履歴:** 本書は開発段階の設計・検証記録であり、現行仕様の
> 説明ではない。現行の利用方法とビルド手順は
> [README](../README.md) と [build.md](build.md) を参照。

The FM-11 ROM loads two 256-byte sectors at 07C0:0000. IPL relocates to
0100:0000 and reads 0x7000 bytes from disk offset 512 to physical 04000h.
IO.SYS is a fixed 0x2000-byte slot, including the OEM driver, SYSINIT,
messages and hardware routines at 0580:0000. MSDOS.SYS occupies a zero-padded
0x5000-byte slot beginning 0600:0000. SYSINIT relocates itself to the top of
128 KiB, invokes DOSINIT and loads COMMAND.COM from FAT12. The final DOS
location is the same as the current DOS location, so the entire IO.SYS slot
remains reserved. The DMA bounce at physical 02000h and stack at 03F00h
are below the resident image.

Synchronous device requests use the caller's stack and preserve registers
and FLAGS. The temporary private stack experiment was removed. The full
0x800-byte hardware slot is available again; the image layout is unchanged.

FAT12: 640 logical 512-byte sectors, 57 reserved, 2 FATs of 2 sectors,
64 root entries, 1 sector/cluster. The three system files also appear in
the FAT12 filesystem; the IPL uses the reserved copies, not the FAT chains.
SYS/FORMAT support and updating the reserved copies are future work.
Do not replace IO.SYS or MSDOS.SYS by an ordinary file copy.

Stage 1 limitations: Stage 1 originally one 2D drive, fixed 128 KiB, no asynchronous keyboard
IRQ, software-stored date/time (no ticking), PRN uses serial, no true write
verification, no validated media-change detection. 2D boot and COPY verified in both emulators. The original Microsoft snapshot remains unchanged.
