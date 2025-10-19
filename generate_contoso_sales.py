import sqlite3, random, os
from pathlib import Path
from datetime import date, timedelta

# ---- Dossier cible: shared/database/data-generator/contoso-sales.db
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "database" / "contoso-sales.db"

SCHEMA_SQL = r"""
PRAGMA journal_mode = WAL;
PRAGMA synchronous = NORMAL;

CREATE TABLE IF NOT EXISTS sales_data (
  id             INTEGER PRIMARY KEY,
  order_id       TEXT,
  order_date     TEXT,
  year           INTEGER,
  month          INTEGER,
  region         TEXT,
  country        TEXT,
  city           TEXT,
  customer_id    TEXT,
  customer_name  TEXT,
  product_id     TEXT,
  product_name   TEXT,
  product_type   TEXT,
  main_category  TEXT,
  sub_category   TEXT,
  unit_price     REAL,
  quantity       INTEGER,
  discount       REAL,
  revenue        REAL,
  cost           REAL,
  profit         REAL
);

CREATE INDEX IF NOT EXISTS idx_sales_year       ON sales_data(year);
CREATE INDEX IF NOT EXISTS idx_sales_region     ON sales_data(region);
CREATE INDEX IF NOT EXISTS idx_sales_ptype      ON sales_data(product_type);
CREATE INDEX IF NOT EXISTS idx_sales_mcategory  ON sales_data(main_category);
"""

REGIONS = ["Europe", "North America", "APAC", "MEA", "LATAM"]
COUNTRIES_BY_REGION = {
    "Europe": ["Germany", "France", "Spain", "Italy", "UK"],
    "North America": ["USA", "Canada", "Mexico"],
    "APAC": ["Japan", "China", "Australia", "Singapore"],
    "MEA": ["UAE", "Saudi Arabia", "South Africa", "Morocco"],
    "LATAM": ["Brazil", "Argentina", "Chile", "Peru"]
}
CITIES = ["City A", "City B", "City C", "City D"]

MAIN_CATEGORIES = ["Camping", "Hiking", "Climbing", "Cycling"]
PRODUCT_TYPES    = ["Tent", "Backpack", "Accessory", "Shoes", "Helmet"]
SUB_CATEGORIES   = ["Premium", "Standard", "Budget"]

PRODUCTS = [
    ("P-TENT-01",  "Alpine Tent 2P",    "Tent",      "Camping"),
    ("P-TENT-02",  "Family Tent 6P",    "Tent",      "Camping"),
    ("P-BPK-01",   "Trail Backpack",    "Backpack",  "Hiking"),
    ("P-ACC-01",   "LED Headlamp",      "Accessory", "Hiking"),
    ("P-SHOE-01",  "Grip Shoes",        "Shoes",     "Climbing"),
    ("P-HELM-01",  "Road Helmet",       "Helmet",    "Cycling"),
]

def random_date(year: int, month: int) -> str:
    # pick a day safely in the month
    start = date(year, month, 1)
    # rough month length; fine for synthetic
    days = 28 if month == 2 else 30
    d = start + timedelta(days=random.randint(0, days-1))
    return d.isoformat()

def main(n_rows=50000, years=range(2018, 2025)):
    if DB_PATH.exists():
        DB_PATH.unlink()  # clean rebuild

    con = sqlite3.connect(str(DB_PATH))
    cur = con.cursor()
    cur.executescript(SCHEMA_SQL)

    rows = []
    for _ in range(n_rows):
        year = random.choice(list(years))
        month = random.randint(1, 12)
        region = random.choice(REGIONS)
        country = random.choice(COUNTRIES_BY_REGION[region])
        city = random.choice(CITIES)

        cust_id = f"CUST-{random.randint(1000,9999)}"
        cust_name = f"Customer {cust_id[-4:]}"
        prod_id, prod_name, ptype, mcat = random.choice(PRODUCTS)
        subcat = random.choice(SUB_CATEGORIES)

        unit_price = round(random.uniform(10, 500), 2)
        qty = random.randint(1, 20)
        discount = round(random.choice([0, 0.05, 0.1, 0.15, 0.2, 0.25]), 2)

        gross = unit_price * qty
        revenue = round(gross * (1 - discount), 2)
        cost = round(revenue * random.uniform(0.6, 0.9), 2)
        profit = round(revenue - cost, 2)

        order_id = f"SO-{random.randint(100000,999999)}"
        order_date = random_date(year, month)

        rows.append((
            order_id, order_date, year, month, region, country, city,
            cust_id, cust_name, prod_id, prod_name, ptype, mcat, subcat,
            unit_price, qty, discount, revenue, cost, profit
        ))

    cur.executemany("""
        INSERT INTO sales_data (
          order_id, order_date, year, month, region, country, city,
          customer_id, customer_name, product_id, product_name, product_type,
          main_category, sub_category, unit_price, quantity, discount,
          revenue, cost, profit
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    """, rows)

    con.commit()
    cur.execute("ANALYZE;")
    con.commit()
    con.close()
    print(f"✅ Created DB with {n_rows} rows at: {DB_PATH}")

if __name__ == "__main__":
    main()
