.DEFAULT_GOAL := help

PYTHON_BOOTSTRAP ?= python3.12
PYTHON := .venv/bin/python
TESTS ?=
STAGE ?=
REFERENCE_PYTHON := sys.implementation.name == "cpython" and sys.version_info[:3] == (3, 12, 3)

.PHONY: help setup test lint demo check-venv

help:
	@printf '%s\n' \
		'make setup    Create or update the locked Python environment' \
		'make test     Run pytest (optionally set TESTS to files or test nodes)' \
		'make lint     Check Python indentation and Git diff whitespace' \
		'make demo     Run the G2 noiseless sequence demo' \
		'make demo STAGE=ofdm   Run the G3 round trip and A0 noiseless demo' \
		'make demo STAGE=awgn   Run the G3 AWGN detection sweep' \
		'make demo STAGE=channel   Run the G4 UAV channel checks' \
		'make demo STAGE=a1   Run the G5 coarse CFO acquisition checks' \
		'make demo STAGE=a2   Run the G6 fine CFO and C3 acceptance checks' \
		'PYTHON_BOOTSTRAP defaults to python3.12 and must be CPython 3.12.3.'

setup:
	@command -v "$(PYTHON_BOOTSTRAP)" >/dev/null || { \
		printf '%s\n' 'CPython 3.12.3 is required. Set PYTHON_BOOTSTRAP to its executable.' >&2; exit 1; }
	@"$(PYTHON_BOOTSTRAP)" -I -c 'import sys; sys.exit(0 if $(REFERENCE_PYTHON) else "CPython 3.12.3 is required. Set PYTHON_BOOTSTRAP to its executable.")'
	@if [ ! -e .venv ]; then "$(PYTHON_BOOTSTRAP)" -I -m venv .venv; fi
	@$(MAKE) --no-print-directory check-venv
	$(PYTHON) -I -m pip install --no-deps -r requirements.lock
	$(PYTHON) -I -m pip install --no-build-isolation --no-deps -e .
	$(PYTHON) -I -m pip check

check-venv:
	@test -x "$(PYTHON)" && test -f .venv/pyvenv.cfg || { \
		printf '%s\n' 'Missing or incomplete .venv. Move any incomplete .venv aside and run make setup.' >&2; exit 1; }
	@$(PYTHON) -I -c 'import sys; from pathlib import Path; isolated = sys.prefix != sys.base_prefix and "include-system-site-packages = false" in Path(".venv/pyvenv.cfg").read_text().splitlines(); sys.exit(0 if $(REFERENCE_PYTHON) and isolated else "Move the incompatible .venv aside and run make setup to create an isolated CPython 3.12.3 environment.")'

test: check-venv
	$(PYTHON) -I -m pytest -q $(TESTS)

lint: check-venv
	@diagnostics="$$( $(PYTHON) -I -m tabnanny src experiments tests 2>&1 )" || { \
		printf '%s\n' "$$diagnostics" >&2; exit 1; }; \
	if [ -n "$$diagnostics" ]; then printf '%s\n' "$$diagnostics" >&2; exit 1; fi
	git diff --check
	git diff --cached --check

demo: check-venv
ifeq ($(strip $(STAGE)),)
	$(PYTHON) -I experiments/demo_noiseless.py --output-dir results/g2
else
	$(PYTHON) -I experiments/demo_sync.py "$(STAGE)"
endif
