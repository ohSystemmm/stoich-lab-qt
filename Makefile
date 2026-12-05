APP_NAME := StoichLabQt
PACKAGE := stoich_lab
ENTRY_POINT := src/stoich_lab/__main__.py

VENV_PYTHON := $(wildcard .venv/Scripts/python.exe)
ifeq ($(VENV_PYTHON),)
  VENV_PYTHON := $(wildcard .venv/bin/python)
endif
PYTHON ?= $(if $(VENV_PYTHON),$(VENV_PYTHON),python)

BUILD_DIR := build
DIST_DIR := dist
ASSETS_DIR := assets
RC_FILE := $(ASSETS_DIR)/app.rc
ICO_FILE := $(ASSETS_DIR)/app-icon.ico
RES_FILE := $(BUILD_DIR)/app.res

# Packaging mode: onefile | onedir
MODE ?= onefile
ifeq ($(MODE),onedir)
  PYINSTALLER_MODE := --onedir
else
  PYINSTALLER_MODE := --onefile
endif

.DEFAULT_GOAL := help
.PHONY: all resources rc build exe run test clean info help

all: build

resources:
	"$(PYTHON)" scripts/build_resources.py

rc: resources
	@"$(PYTHON)" -c "import os, shutil, subprocess, sys; os.makedirs('$(BUILD_DIR)', exist_ok=True); windres=shutil.which('windres'); rc=shutil.which('rc'); cmd=[windres, '$(RC_FILE)', '-O', 'coff', '-o', '$(RES_FILE)'] if windres else ([rc, '/fo', '$(RES_FILE)', '$(RC_FILE)'] if rc else None); print('Compiling $(RC_FILE) -> $(RES_FILE)' if cmd else 'RC tool not on PATH; using $(ICO_FILE) directly via PyInstaller'); sys.exit(subprocess.call(cmd) if cmd else 0)"

build: rc
	"$(PYTHON)" -m PyInstaller \
		--noconfirm \
		--clean \
		--windowed \
		$(PYINSTALLER_MODE) \
		--name "$(APP_NAME)" \
		--icon "$(abspath $(ICO_FILE))" \
		--paths "$(abspath src)" \
		--add-data "$(abspath $(ASSETS_DIR));$(ASSETS_DIR)" \
		--distpath "$(DIST_DIR)" \
		--workpath "$(BUILD_DIR)/pyinstaller" \
		--specpath "$(BUILD_DIR)" \
		"$(ENTRY_POINT)"

exe: build

run: resources
	"$(PYTHON)" -c "import os, subprocess, sys; env=dict(os.environ); env['PYTHONPATH']='src'; sys.exit(subprocess.call([sys.executable, '-m', '$(PACKAGE)'], env=env))"

test: resources
	"$(PYTHON)" -m pytest -v

clean:
	"$(PYTHON)" -c "import pathlib, shutil; [shutil.rmtree(p, ignore_errors=True) for p in ('$(BUILD_DIR)', '$(DIST_DIR)', '.pytest_cache')]; [p.unlink() for p in pathlib.Path('.').glob('*.spec') if p.exists()]"

info:
	@echo Project:     $(APP_NAME)
	@echo Package:     $(PACKAGE)
	@echo Entrypoint:  $(ENTRY_POINT)
	@echo Python:      $(PYTHON)
	@echo Mode:        $(MODE)
	@echo RC Resource: $(RC_FILE)
	@echo Icon File:   $(ICO_FILE)
	@echo Build Dir:   $(BUILD_DIR)
	@echo Dist Dir:    $(DIST_DIR)

help:
	@echo "StoichLab Qt Makefile targets:"
	@echo "  make run        Generate icons/resources and launch the Qt GUI"
	@echo "  make test       Run the pytest unit and UI test suite"
	@echo "  make resources  Generate $(ICO_FILE) and spinbox UI icons"
	@echo "  make build      Compile standalone Windows executable in $(DIST_DIR)/"
	@echo "  make exe        Alias for build"
	@echo "  make clean      Remove build/, dist/, .pytest_cache/, and *.spec"
	@echo "  make info       Print active paths and build settings"
	@echo ""
	@echo "Options: MODE=onefile|onedir (default: onefile), PYTHON=<path>"