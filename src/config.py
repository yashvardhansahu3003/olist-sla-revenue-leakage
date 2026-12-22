from pathlib import Path
import os
from dotenv import load_dotenv

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DATA_DIR = Path(os.getenv("RAW_DATA_DIR", PROJECT_ROOT / "data" / "raw"))
SQL_DIR = PROJECT_ROOT / "sql"
EXPORT_DIR = Path(os.getenv("EXPORT_DIR", PROJECT_ROOT / "data" / "exports"))
EXCEL_DIR = PROJECT_ROOT / "excel"
TABLEAU_DIR = PROJECT_ROOT / "tableau"
TABLEAU_DATA_DIR = TABLEAU_DIR / "data"
REPORTS_DIR = Path(os.getenv("REPORTS_DIR", PROJECT_ROOT / "reports"))
FIGURES_DIR = REPORTS_DIR / "figures"

PG_DATA_DIR = Path(os.getenv("PG_DATA_DIR", PROJECT_ROOT / ".pgdata"))
DATABASE_URL = os.getenv("DATABASE_URL")

SLA_SEVERE_BREACH_DAYS = int(os.getenv("SLA_SEVERE_BREACH_DAYS", "3"))

RAW_CSV_TABLE_MAP = [
    ("olist_customers_dataset.csv", "raw.olist_customers_dataset"),
    ("olist_geolocation_dataset.csv", "raw.olist_geolocation_dataset"),
    ("olist_order_items_dataset.csv", "raw.olist_order_items_dataset"),
    ("olist_order_payments_dataset.csv", "raw.olist_order_payments_dataset"),
    ("olist_order_reviews_dataset.csv", "raw.olist_order_reviews_dataset"),
    ("olist_orders_dataset.csv", "raw.olist_orders_dataset"),
    ("olist_products_dataset.csv", "raw.olist_products_dataset"),
    ("olist_sellers_dataset.csv", "raw.olist_sellers_dataset"),
    ("product_category_name_translation.csv", "raw.product_category_name_translation"),
]
