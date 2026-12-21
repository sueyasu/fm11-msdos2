# CLOCK-1: DOS clock from FM-11 PTM

Both builds use the resident CLOCK device. DOS TIME.ASM expects a
six-byte record: word days since 1980-01-01, minute, hour, hundredths,
second. DOS converts the day counter to calendar date and FAT timestamps.
The driver does not duplicate the calendar algorithm.

Emulator evidence: fm11-emulator tests/machine_ptm_time.cpp verifies
PTM -> PIC IRQ0 -> vector 08h; tests/realtime_ptm.cpp verifies 19200 Hz
and timer 2 latch 383 -> 20 ms (384 clocks). Continuous control 40h.
Program FD39=40h, FD3C=01h, FD3D=7Fh; preserve timer 1.
FD02=14h enables PTM and USART RxRDY (write-only mask).
Install INT 08h during RE_INIT, unmask only IRQ0 in PIC, preserve IRQ3/4.
Read FD39 and FD3C to acknowledge timer 2, then specific PIC EOI 60h.
Add two hundredths per IRQ, carry into seconds/minutes/hours/day.
Read/write six bytes under saved FLAGS/CLI to prevent torn snapshots.
ISR preserves AX/DX and uses CS-relative data; no DOS calls or I/O
except acknowledgement, no keyboard/disk request modifications.
HLT remains interrupt driven; timer wakes CPU 50 times per second.
No RTC initialization or persistence; date/time still set at boot.
Latched hardware interrupts can coalesce if masked longer than one
period, so prolonged CLI or host suspension can lose elapsed ticks.
The external clock is established from the FM-11 schematic; physical hardware operation is not yet verified. No claim of wall-clock synchronization.

## Verification

make test-build, make, make japanese, verify-images, verify-japanese.
Run TIME twice with a delay (press Enter to leave unchanged), check
elapsed seconds. Set DATE to Dec 31 and TIME to 23:59:55; after ten
seconds DATE must show Jan 1 and TIME after midnight. Test leap-day
rollovers, file creation timestamps (DIR), long floppy/HDD COPY,
keyboard and AUX, CPU load while waiting. Use expendable images.
Host unit tests cover a reference rollover model and source contracts,
not actual assembled ISR execution. No local assembler or guest run.

## Acceptance

Maintainer confirmed TIME advances, ECHO redirection produces current FAT
file timestamp, and midnight advances DATE. COPY of an existing file
preserves source timestamp by design (COPYPROC.ASM). CLOCK-1 accepted.

The corrected driver requires the PTM hardware update; it is not compatible with the old 9700 Hz emulation.
