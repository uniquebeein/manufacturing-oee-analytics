PY := .venv/bin/python

.PHONY: setup data sample db notebook marts test all

setup:            ## create virtualenv and install the project in editable mode
	python3 -m venv .venv
	$(PY) -m pip install --upgrade pip
	$(PY) -m pip install -r requirements.txt
	$(PY) -m pip install -e .

data:             ## simulate Jan-Jun 2026 -> data/raw/ (MES export, with data-quality problems)
	$(PY) scripts/generate_data.py --out data/raw

sample:           ## two weeks of data -> data/sample/ (small, versioned in git)
	$(PY) scripts/generate_data.py --out data/sample --days 14

db:               ## load raw -> DuckDB, clean into core, run checks -> data/plant.duckdb + DQ report
	$(PY) scripts/build_db.py --raw data/raw --db data/plant.duckdb

notebook:         ## run the analysis notebook (SQL views -> charts in reports/figures/)
	cd notebooks && ../$(PY) -m jupyter nbconvert --to notebook --execute --inplace 01_oee_analysis.ipynb

marts:            ## Tableau tables -> data/marts/*.csv
	$(PY) scripts/export_marts.py

all: data db notebook marts   ## everything from scratch

test:             ## run unit tests
	$(PY) -m pytest -q
