# COPY diagnostics

Build with `make boot-2d-diag`. The normal DOS kernel and COMMAND.COM
are reused, and the normal IO.SYS and images are unchanged.
Mount build/images/diag/fm11_msdos2_2d.d88 as 2D drive 0.
Capture USART0 output using the emulator serial configuration (4800 bps,
8N1 on the physical link). Trace fields are hexadecimal.

- W> handle requested-byte-count buffer-segment buffer-offset
- W< returned-AX returned-CX returned-FLAGS (bit 0 = CF)
- D> command logical-LBA requested-sector-count buffer-segment buffer-offset
- D< command logical-LBA completed-sector-count device-status
- C raw-character-code (before CHARACTER OUT)

The INT 21h hook is installed by RE_INIT, intercepts AH=40h only and
chains the original handler. No diagnostic DOS calls are made. Writes
to the console also appear as W records when issued through AH=40h.
The device driver logs the raw byte before transmitting it to the
subsystem. Read and write requests log their returned packet values.
Serial trace output is synchronous and changes execution timing;
an unconnected or non-ready USART may lose trace bytes.
Start from a fresh image and capture boot through COPY COMMAND.COM TEST.COM,
then DIR. To compare file data, stop the emulator and inspect the image.
No kernel or filesystem changes are intended.
