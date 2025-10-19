import sqlite3

con = sqlite3.connect("database/discussions.db")
cur = con.cursor()

cur.execute("SELECT name FROM sqlite_master WHERE type='table';")
print("Tables:", [r[0] for r in cur.fetchall()])

cur.execute("PRAGMA table_info(discussions);")
print("Columns:", [r[1] for r in cur.fetchall()])

cur.execute("SELECT COUNT(*) FROM discussions;")
print("Rows:", cur.fetchone()[0])

con.close()
