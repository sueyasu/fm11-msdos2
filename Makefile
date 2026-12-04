PYTHON ?= python3
DOSBOX ?= dosbox
.PHONY: all core prepare check clean
all: core
check:
	$(PYTHON) tools/import_upstream.py --check
prepare:
	$(PYTHON) tools/build_core.py --prepare-only
core:
	$(PYTHON) tools/build_core.py --dosbox "$(DOSBOX)"
clean:
	rm -rf build/core build/system
