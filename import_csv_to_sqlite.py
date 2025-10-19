import sqlite3, pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "shared" / "database" / "data-generator" / "contoso-sales.db"
CSV    = ROOT / "shared" / "files" / "sales_data.csv"   # adapte le chemin

SCHEMA = (ROOT / "schema.sql").read_text(encoding="utf-8")

con = sqlite3.connect(str(DB_PATH))
cur = con.cursor()
cur.executescript(SCHEMA)

# IMPORTANT : les colonnes du CSV doivent correspondre à la table
df = pd.read_csv(CSV)
df.to_sql("sales_data", con, if_exists="append", index=False)

con.execute("ANALYZE;")
con.commit()
con.close()
print(f"✅ Imported {len(df)} rows into {DB_PATH}")
