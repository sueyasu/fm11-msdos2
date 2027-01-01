PYTHON ?= python3
DOSBOX ?= dosbox
NASM ?= nasm

SYSTEM := build/system
IMAGES := build/images
CORE_OUTPUTS := $(SYSTEM)/MSDOS.SYS $(SYSTEM)/COMMAND.COM
CHKDSK := $(SYSTEM)/CHKDSK.COM
SYS := $(SYSTEM)/SYS.COM
FORMAT := $(SYSTEM)/FORMAT.COM
FDISK := $(SYSTEM)/FDISK.COM
STANDARD_NAMES := EDLIN.COM DEBUG.COM MORE.COM FC.EXE FIND.EXE SORT.EXE EXE2BIN.EXE
STANDARD_UTILS := $(addprefix $(SYSTEM)/,$(STANDARD_NAMES))
CHKDSK_INPUTS := tools/build_chkdsk.py tools/build_core.py $(addprefix upstream/source/,CHKDSK.ASM CHKPROC.ASM CHKMES.ASM) upstream/bin/EXE2BIN.EXE
CORE_WORK := $(addprefix build/core/,MASM.EXE LINK.EXE DOSSYM.ASM DOSMAC.ASM DEVSYM.ASM)
CORE_INPUTS := tools/boot_layout.py tools/build_core.py tools/patch_japanese.py fm11/io/jpedit.inc tools/import_upstream.py upstream-manifest.json \
	$(wildcard upstream/source/*.ASM) upstream/source/DOSLINK upstream/source/COMLINK \
	upstream/bin/LINK.EXE upstream/bin/EXE2BIN.EXE \
	$(wildcard third_party/elliott-msdos211/*)
IO_INPUTS := tools/build_io.py tools/boot_layout.py tools/patch_japanese.py fm11/io/driver.asm fm11/io/ansi.inc fm11/io/hardware.asm fm11/io/mdc.inc fm11/io/jpcon.inc fm11/io/fep.inc fm11/io/skk.inc fm11/io/fepscr.inc tools/gen_romaji.py fm11/io/clock.inc \
	upstream/source/SYSINIT.ASM
IMAGE_OUTPUTS := $(IMAGES)/fm11_msdos2_2d.d88 $(IMAGES)/fm11_msdos2_2d.raw
HD_IMAGES := $(IMAGES)/fm11_msdos2_2hd.d88 $(IMAGES)/fm11_msdos2_2hd.raw

.PHONY: all core prepare check clean boot-2d boot-2hd boot-hdd boot-2d-diag io chkdsk sys format rebuild-core test-build utilities verify-images
.DELETE_ON_ERROR:
all: boot-2d boot-2hd boot-hdd
check:
	$(PYTHON) tools/import_upstream.py --check
	$(PYTHON) -c 'from tools.build_core import check_elliott; check_elliott()'
	$(PYTHON) tools/vendor_skk.py
test-build: $(SYS) $(FORMAT) $(SYSTEM)/FDISK.COM $(SYSTEM)/HDDTEST.COM build/ipl_mbr.bin build/ipl_hdd2.bin
	$(PYTHON) tests/test_chkdsk_images.py
	$(PYTHON) tests/test_standard_utilities.py
	$(PYTHON) tests/test_hdd_image.py
	$(PYTHON) tests/test_hdd_transport.py
	$(PYTHON) tests/test_hdd_partitions.py
	$(PYTHON) tests/test_hdd_management.py
	$(PYTHON) tests/test_floppy_images.py
	$(PYTHON) tests/test_floppy_pair_geometry.py
	$(PYTHON) tests/test_disk_runs.py
	$(PYTHON) tests/test_mfm_utilities.py
	$(PYTHON) tests/test_drive_mapping.py
	$(PYTHON) tests/test_buffer_defaults.py
	$(PYTHON) tests/test_irq_input.py
	$(PYTHON) tests/test_elliott_sources.py
	$(PYTHON) tests/test_link_map.py
	$(PYTHON) tests/test_source_normalization.py
	$(PYTHON) tests/test_verify_images.py
	$(PYTHON) tests/test_japanese_console.py
	$(PYTHON) tests/test_japanese_core.py
	$(PYTHON) tests/test_clock.py
	$(PYTHON) tests/test_fep.py
	$(PYTHON) tests/test_boot_layout.py
	$(PYTHON) tests/test_skk_dictionary.py
	$(PYTHON) tests/test_kanji_dictionary.py

# Read-only verification; never regenerate a mounted or modified image.
verify-images:
	$(PYTHON) tools/verify_images.py
prepare:
	$(PYTHON) tools/build_core.py --prepare-only

# GNU make 4.3 grouped targets: one invocation creates all outputs.
# Existing successful builds are reusable immediately after git pull.
core: $(CORE_OUTPUTS) $(CORE_WORK)
$(CORE_OUTPUTS) $(CORE_WORK) &: $(CORE_INPUTS)
	$(PYTHON) tools/build_core.py --dosbox "$(DOSBOX)"

chkdsk: $(CHKDSK)
$(CHKDSK): $(CHKDSK_INPUTS) $(CORE_WORK)
	$(PYTHON) tools/build_chkdsk.py --dosbox "$(DOSBOX)"

utilities: $(STANDARD_UTILS)
$(STANDARD_UTILS): $(SYSTEM)/%: upstream/bin/%
	mkdir -p $(SYSTEM)
	cp $< $@

io: $(SYSTEM)/IO.SYS
$(SYSTEM)/IO.SYS: $(IO_INPUTS) $(CORE_OUTPUTS) $(CORE_WORK)
	$(PYTHON) tools/build_io.py --dosbox "$(DOSBOX)" --nasm "$(NASM)"

build/ipl_2d.bin: fm11/ipl/ipl_floppy.asm
	mkdir -p build
	$(NASM) -f bin $< -o $@

build/ipl_2hd.bin: fm11/ipl/ipl_floppy.asm
	mkdir -p build
	$(NASM) -D MEDIA_2HD=1 -f bin $< -o $@

build/ipl_hdd.bin: fm11/ipl/ipl_hdd.asm fm11/io/mdc.inc
	mkdir -p build
	$(NASM) -f bin $< -o $@

sys: $(SYS)
$(SYS): fm11/utils/sys.asm build/ipl_2d.bin build/ipl_2hd.bin build/ipl_hdd.bin
	mkdir -p $(SYSTEM)
	$(NASM) -f bin $< -o $@

format: $(FORMAT)
$(FORMAT): fm11/utils/sys.asm fm11/utils/format.inc build/ipl_2d.bin build/ipl_2hd.bin build/ipl_hdd.bin
	mkdir -p $(SYSTEM)
	$(NASM) -D FORMAT_BUILD=1 -f bin $< -o $@

boot-hdd: $(IMAGES)/fm11_msdos2_hdd.img
$(IMAGES)/fm11_msdos2_hdd.img: build/ipl_hdd.bin $(SYSTEM)/IO.SYS $(CORE_OUTPUTS) $(CHKDSK) $(SYS) $(FORMAT) $(FDISK) $(STANDARD_UTILS) tools/mk_boot_floppy.py tools/mk_hdd_test.py tools/boot_layout.py Makefile
	$(PYTHON) tools/mk_boot_floppy.py --media hdd --ipl build/ipl_hdd.bin --io $(SYSTEM)/IO.SYS --dos $(SYSTEM)/MSDOS.SYS --command $(SYSTEM)/COMMAND.COM --chkdsk $(CHKDSK) --sys $(SYS) --format $(FORMAT) --fdisk $(FDISK) --utilities-dir $(SYSTEM) --output $(IMAGES)

boot-2hd: $(HD_IMAGES)
$(HD_IMAGES) &: build/ipl_2hd.bin $(SYSTEM)/IO.SYS $(CORE_OUTPUTS) $(CHKDSK) $(SYS) $(FORMAT) $(FDISK) $(STANDARD_UTILS) tools/mk_boot_floppy.py tools/mk_hdd_test.py tools/boot_layout.py Makefile
	$(PYTHON) tools/mk_boot_floppy.py --media 2hd --ipl build/ipl_2hd.bin --io $(SYSTEM)/IO.SYS --dos $(SYSTEM)/MSDOS.SYS --command $(SYSTEM)/COMMAND.COM --chkdsk $(CHKDSK) --sys $(SYS) --format $(FORMAT) --fdisk $(FDISK) --utilities-dir $(SYSTEM) --output $(IMAGES)

boot-2d: $(IMAGE_OUTPUTS)
$(IMAGE_OUTPUTS) &: build/ipl_2d.bin $(SYSTEM)/IO.SYS $(CORE_OUTPUTS) $(CHKDSK) $(SYS) $(FORMAT) $(FDISK) $(STANDARD_UTILS) tools/mk_boot_floppy.py tools/mk_hdd_test.py tools/boot_layout.py Makefile
	$(PYTHON) tools/mk_boot_floppy.py --ipl build/ipl_2d.bin --io $(SYSTEM)/IO.SYS --dos $(SYSTEM)/MSDOS.SYS --command $(SYSTEM)/COMMAND.COM --chkdsk $(CHKDSK) --sys $(SYS) --format $(FORMAT) --fdisk $(FDISK) --utilities-dir $(SYSTEM) --output $(IMAGES)

# Separate diagnostic image: does not change normal IO.SYS or rebuild DOS.
DIAG_IMAGES := build/images/diag/fm11_msdos2_2d.d88 build/images/diag/fm11_msdos2_2d.raw
build/system-diag/IO.SYS: $(IO_INPUTS) $(CORE_OUTPUTS) $(CORE_WORK)
	$(PYTHON) tools/build_io.py --dosbox "$(DOSBOX)" --nasm "$(NASM)" --diagnostics
boot-2d-diag: $(DIAG_IMAGES)
$(DIAG_IMAGES) &: build/ipl_2d.bin build/system-diag/IO.SYS $(CORE_OUTPUTS) $(CHKDSK) $(SYS) $(FORMAT) $(FDISK) $(STANDARD_UTILS) tools/mk_boot_floppy.py tools/mk_hdd_test.py tools/boot_layout.py Makefile
	$(PYTHON) tools/mk_boot_floppy.py --ipl build/ipl_2d.bin --io build/system-diag/IO.SYS --dos $(SYSTEM)/MSDOS.SYS --command $(SYSTEM)/COMMAND.COM --chkdsk $(CHKDSK) --sys $(SYS) --format $(FORMAT) --fdisk $(FDISK) --utilities-dir $(SYSTEM) --output build/images/diag

# JP-3 independent Japanese kernel/shell and Japanese console.
.PHONY: japanese verify-japanese
JP_SYSTEM := build/system-ja
JP_IMAGES := build/images/ja
JP_FILES := $(addprefix $(JP_SYSTEM)/,MSDOS.SYS COMMAND.COM CHKDSK.COM SYS.COM FORMAT.COM FDISK.COM $(STANDARD_NAMES))
$(JP_SYSTEM)/%: $(SYSTEM)/%
	mkdir -p $(JP_SYSTEM)
	cp $< $@
JP_CORE_OUTPUTS := $(JP_SYSTEM)/MSDOS.SYS $(JP_SYSTEM)/COMMAND.COM
JP_CORE_WORK := $(addprefix build/core-ja/,MASM.EXE LINK.EXE DOSSYM.ASM DOSMAC.ASM DEVSYM.ASM)
$(JP_CORE_OUTPUTS) $(JP_CORE_WORK) &: $(CORE_INPUTS)
	$(PYTHON) tools/build_core.py --dosbox "$(DOSBOX)" --japanese
# Japanese utilities are built from original sources, not copied from English.
JP_UTIL_INPUTS := tools/build_utilities.py tools/patch_utilities.py tools/build_core.py $(JP_CORE_WORK)
$(JP_SYSTEM)/CHKDSK.COM: $(CHKDSK_INPUTS) tools/patch_utilities.py $(JP_CORE_WORK)
	$(PYTHON) tools/build_chkdsk.py --dosbox "$(DOSBOX)" --japanese
$(JP_SYSTEM)/EDLIN.COM: $(JP_UTIL_INPUTS) $(addprefix upstream/source/,EDLIN.ASM EDLPROC.ASM EDLMES.ASM)
	$(PYTHON) tools/build_utilities.py --dosbox "$(DOSBOX)" EDLIN
$(JP_SYSTEM)/MORE.COM: $(JP_UTIL_INPUTS) $(addprefix upstream/source/,MORE.ASM MOREMES.ASM)
	$(PYTHON) tools/build_utilities.py --dosbox "$(DOSBOX)" MORE
$(JP_SYSTEM)/FIND.EXE: $(JP_UTIL_INPUTS) $(addprefix upstream/source/,FIND.ASM FINDMES.ASM)
	$(PYTHON) tools/build_utilities.py --dosbox "$(DOSBOX)" FIND
$(JP_SYSTEM)/SORT.EXE: $(JP_UTIL_INPUTS) $(addprefix upstream/source/,SORT.ASM SORTMES.ASM)
	$(PYTHON) tools/build_utilities.py --dosbox "$(DOSBOX)" SORT
$(JP_SYSTEM)/FC.EXE: $(JP_UTIL_INPUTS) $(addprefix upstream/source/,FC.ASM FCMES.ASM)
	$(PYTHON) tools/build_utilities.py --dosbox "$(DOSBOX)" FC
$(JP_SYSTEM)/DEBUG.COM: $(JP_UTIL_INPUTS) $(addprefix upstream/source/,DEBUG.ASM DEBCOM1.ASM DEBCOM2.ASM DEBASM.ASM DEBUASM.ASM DEBCONST.ASM DEBMES.ASM DEBDATA.ASM DEBEQU.ASM)
	$(PYTHON) tools/build_utilities.py --dosbox "$(DOSBOX)" DEBUG
$(JP_SYSTEM)/IO.SYS: $(IO_INPUTS) $(JP_CORE_OUTPUTS) $(JP_CORE_WORK)
	$(PYTHON) tools/build_io.py --dosbox "$(DOSBOX)" --nasm "$(NASM)" --japanese
japanese: $(JP_IMAGES)/fm11_msdos2_2d.d88 $(JP_IMAGES)/fm11_msdos2_2d.raw $(JP_IMAGES)/fm11_msdos2_2hd.d88 $(JP_IMAGES)/fm11_msdos2_2hd.raw $(JP_IMAGES)/fm11_msdos2_hdd.img
$(JP_SYSTEM)/JPAPI.COM: fm11/utils/jptest.asm
	mkdir -p $(JP_SYSTEM)
	$(NASM) -f bin $< -o $@
JP_RELEASE_COMMON := tools/mk_skk_dictionary.py $(JP_SYSTEM)/IO.SYS $(JP_FILES) tools/mk_boot_floppy.py tools/mk_hdd_test.py tools/boot_layout.py tools/mk_jp_fixture.py Makefile
JP_COMMON := $(JP_RELEASE_COMMON) $(JP_SYSTEM)/JPAPI.COM
$(JP_IMAGES)/fm11_msdos2_2d.d88 $(JP_IMAGES)/fm11_msdos2_2d.raw &: build/ipl_2d.bin $(JP_COMMON)
	$(PYTHON) tools/mk_jp_fixture.py --media 2d --output $(JP_IMAGES)
$(JP_IMAGES)/fm11_msdos2_2hd.d88 $(JP_IMAGES)/fm11_msdos2_2hd.raw &: build/ipl_2hd.bin $(JP_COMMON)
	$(PYTHON) tools/mk_jp_fixture.py --media 2hd --output $(JP_IMAGES)
$(JP_IMAGES)/fm11_msdos2_hdd.img: build/ipl_hdd.bin $(JP_COMMON)
	$(PYTHON) tools/mk_jp_fixture.py --media hdd --output $(JP_IMAGES)
verify-japanese:
	$(PYTHON) tools/verify_images.py --japanese

rebuild-core:
	$(PYTHON) tools/build_core.py --dosbox "$(DOSBOX)"

clean:
	rm -rf build/core build/system build/io build/images build/ipl_2d.bin build/ipl_2hd.bin build/ipl_hdd.bin build/ipl_mbr.bin build/ipl_hdd2.bin build/io-diag build/system-diag build/chkdsk build/chkdsk-ja build/utils-ja build/io-ja build/system-ja build/core-ja

# Explicit network acquisition of pinned, separately licensed dictionary data.
.PHONY: skk-dictionaries japanese-skk
skk-dictionaries:
	$(PYTHON) tools/mk_skk_dictionary.py --download
japanese-skk: skk-dictionaries $(JP_RELEASE_COMMON) build/ipl_2d.bin build/ipl_2hd.bin build/ipl_hdd.bin
	$(PYTHON) tools/mk_jp_fixture.py --skk --media 2d --output build/images/ja-skk
	$(PYTHON) tools/mk_jp_fixture.py --skk --media 2hd --output build/images/ja-skk
	$(PYTHON) tools/mk_jp_fixture.py --skk --media hdd --output build/images/ja-skk
.PHONY: verify-japanese-skk
verify-japanese-skk:
	$(PYTHON) tools/verify_images.py --japanese --skk

.PHONY: compare-kanji
compare-kanji:
	$(PYTHON) tools/compare_kanji.py --download

# JP-7 optional compatibility image; normal distribution images unchanged.
.PHONY: japanese-compat verify-japanese-compat
$(JP_SYSTEM)/JP7.COM: fm11/utils/jp7.asm
	mkdir -p $(JP_SYSTEM)
	$(NASM) -f bin $< -o $@
japanese-compat: $(JP_COMMON) $(JP_SYSTEM)/JP7.COM build/ipl_2hd.bin
	$(PYTHON) tools/mk_jp_fixture.py --media 2hd --compat --output build/images/ja-compat
verify-japanese-compat:
	$(PYTHON) tools/verify_images.py --japanese --compat

# JP-7B separate application image; optional local flat 8.3 input directory.
.PHONY: japanese-apps verify-japanese-apps
APP_DIR ?=
APP_ARG = $(if $(strip $(APP_DIR)),--app-dir "$(APP_DIR)")
japanese-apps: $(JP_COMMON) $(JP_SYSTEM)/JP7.COM build/ipl_2hd.bin tools/jp7_apps.py upstream/bin/MASM.EXE upstream/bin/LINK.EXE
	$(PYTHON) tools/mk_jp_fixture.py --media 2hd --compat --apps $(APP_ARG) --output build/images/ja-apps
verify-japanese-apps:
	$(PYTHON) tools/verify_images.py --japanese --compat --apps $(APP_ARG)

# Standalone word dictionaries and nonbootable FAT12 dictionary media.
.PHONY: skk-floppy skk-floppy-2d skk-floppy-2hd verify-skk-floppy
skk-floppy:
	$(PYTHON) tools/mk_skk_floppy.py --download
skk-floppy-2d:
	$(PYTHON) tools/mk_skk_floppy.py --download --media 2d
skk-floppy-2hd:
	$(PYTHON) tools/mk_skk_floppy.py --download --media 2hd
verify-skk-floppy:
	$(PYTHON) tools/mk_skk_floppy.py --verify

# Acquire original source bytes for repository license/source management.
.PHONY: vendor-skk check-vendored-skk
vendor-skk:
	$(PYTHON) tools/vendor_skk.py --download --require-sources
check-vendored-skk:
	$(PYTHON) tools/vendor_skk.py --require-sources

# HDD-1 raw diagnostic, deliberately excluded from distribution images.
.PHONY: hdd-test
hdd-test: $(SYSTEM)/HDDTEST.COM $(SYSTEM)/IO.SYS
$(SYSTEM)/HDDTEST.COM: fm11/utils/hddtest.asm
	mkdir -p $(SYSTEM)
	$(NASM) -f bin $< -o $@

# Partitioned HDD development images; never replace an existing image.
.PHONY: hdd-partition-tools
hdd-partition-tools: build/ipl_mbr.bin build/ipl_hdd2.bin $(SYSTEM)/IO.SYS $(CORE_OUTPUTS) $(CHKDSK) $(SYS) $(FORMAT) $(FDISK) $(STANDARD_UTILS)
build/ipl_mbr.bin: fm11/ipl/ipl_mbr.asm fm11/io/mdc.inc
	mkdir -p build
	$(NASM) -f bin $< -o $@
build/ipl_hdd2.bin: fm11/ipl/ipl_hdd2.asm fm11/io/mdc.inc
	mkdir -p build
	$(NASM) -f bin $< -o $@

# HDD-3 management utility; explicit target during development.
.PHONY: fdisk
fdisk: $(SYSTEM)/FDISK.COM
$(SYSTEM)/FDISK.COM: fm11/utils/fdisk.asm build/ipl_mbr.bin build/ipl_hdd2.bin
	mkdir -p $(SYSTEM)
	$(NASM) -f bin $< -o $@
