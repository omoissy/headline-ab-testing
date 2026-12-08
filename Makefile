PY ?= python

.PHONY: all install data lint test notebooks site serve

all: install data lint test notebooks site

install:
	$(PY) -m pip install -e ".[dev]"

data:
	$(PY) scripts/download_data.py

lint:
	ruff check src scripts tests

test:
	$(PY) -m pytest -q

# Executed copies go to build/ and replace the committed notebooks only after all five
# succeed, so the tree stays clean while they run and each result's git_dirty flag
# reflects real edits rather than the run's own output.
notebooks:
	mkdir -p build/notebooks
	cd notebooks && for nb in 01_experiment_case_study 02_portfolio_meta_analysis 03_simulations 04_headline_features 05_robustness; do \
		jupyter nbconvert --to notebook --execute --output-dir ../build/notebooks $$nb.ipynb || exit 1; \
	done
	cp build/notebooks/*.ipynb notebooks/

site:
	$(PY) scripts/build_site_data.py

serve:
	$(PY) -m http.server 8000 -d docs
