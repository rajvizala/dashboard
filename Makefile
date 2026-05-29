PYTHON ?= python3
VENV ?= .venv
ifeq ($(OS),Windows_NT)
VENV_PY := $(VENV)/Scripts/python.exe
else
VENV_PY := $(VENV)/bin/python
endif

.PHONY: setup pipeline dashboard

setup:
	$(PYTHON) -m venv $(VENV)
	$(VENV_PY) -m pip install --upgrade pip
	$(VENV_PY) -m pip install -r requirements.txt

pipeline:
	$(VENV_PY) load_data.py
	$(VENV_PY) run_pipeline.py

dashboard:
	$(VENV_PY) -m src.ui.dashboard
