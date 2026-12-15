PY ?= python
NOTEBOOKS := $(sort $(wildcard notebooks/[0-9][0-9]_*.ipynb))

.PHONY: all install data lint typecheck test smoke verify notebooks site serve

all: install data lint test notebooks site

install:
	$(PY) -m pip install -e ".[dev]"

data:
	$(PY) scripts/download_data.py

lint:
	ruff check src scripts tests

typecheck:
	mypy

test:
	$(PY) -m pytest -q

smoke:
	abtest analyze A=41/7165 B=92/7164 C=38/7068 --phi 1.67

# The same checks CI runs on every pull request. Run this before pushing.
verify: lint typecheck test smoke

# Every notebook named like 01_*.ipynb is run, in order, so a new one is picked up
# without editing this file. Executed copies go to build/ and replace the committed
# notebooks only after all of them succeed, so the tree stays clean while they run
# and each result's git_dirty flag reflects real edits rather than the run's own output.
notebooks:
	$(if $(NOTEBOOKS),,$(error no notebooks found in notebooks/))
	mkdir -p build/notebooks
	cd notebooks && for nb in $(notdir $(NOTEBOOKS)); do \
		jupyter nbconvert --to notebook --execute --output-dir ../build/notebooks $$nb || exit 1; \
	done
	cp build/notebooks/*.ipynb notebooks/

site:
	$(PY) scripts/build_site_data.py

serve:
	$(PY) -m http.server 8000 -d docs
