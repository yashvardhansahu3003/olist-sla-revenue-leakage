.PHONY: setup download etl test all clean

PYTHON := .venv/bin/python
PIP := .venv/bin/pip
BASE_URL := https://raw.githubusercontent.com/olist/work-at-olist-data/master/datasets

setup:
	python3 -m venv .venv
	$(PIP) install --upgrade pip
	$(PIP) install -r requirements.txt

download:
	mkdir -p data/raw
	@for f in olist_customers_dataset.csv olist_geolocation_dataset.csv olist_order_items_dataset.csv olist_order_payments_dataset.csv olist_order_reviews_dataset.csv olist_orders_dataset.csv olist_products_dataset.csv olist_sellers_dataset.csv product_category_name_translation.csv; do \
		if [ ! -f "data/raw/$$f" ]; then \
			echo "Downloading $$f..."; \
			curl -fSL "$(BASE_URL)/$$f" -o "data/raw/$$f"; \
		fi; \
	done

etl:
	$(PYTHON) scripts/run_all.py

test:
	.venv/bin/pytest

all: download etl test

clean:
	rm -rf .pgdata __pycache__ .pytest_cache
