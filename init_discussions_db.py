import sqlite3, pathlib

DB = pathlib.Path("database/discussions.db")
SCHEMA = pathlib.Path("database/discussions_schema.sql").read_text(encoding="utf-8")

DB.parent.mkdir(parents=True, exist_ok=True)

con = sqlite3.connect(str(DB))
con.executescript(SCHEMA)
con.commit()
con.close()

print(f"✅ Initialized {DB.resolve()}")
