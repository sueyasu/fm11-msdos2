PYTHON ?= python3
DOSBOX ?= dosbox
NASM ?= nasm
.PHONY: all core prepare check clean boot-2d io
all: boot-2d
check:
	$(PYTHON) tools/import_upstream.py --check
prepare:
	$(PYTHON) tools/build_core.py --prepare-only
core:
	$(PYTHON) tools/build_core.py --dosbox "$(DOSBOX)"
io: core
	$(PYTHON) tools/build_io.py --dosbox "$(DOSBOX)" --nasm "$(NASM)"
boot-2d: io
	$(NASM) -f bin fm11/ipl/ipl_2d.asm -o build/ipl_2d.bin
	$(PYTHON) tools/mk_boot_2d.py --ipl build/ipl_2d.bin --io build/system/IO.SYS --dos build/system/MSDOS.SYS --command build/system/COMMAND.COM --output build/images
clean:
	rm -rf build/core build/system build/io build/images build/ipl_2d.bin
