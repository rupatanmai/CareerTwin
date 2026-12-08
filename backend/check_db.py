
import sqlite3
import os

db_path = "data/careertwin.db"

if not os.path.exists(db_path):
    print("Database file not found!")
else:
    db = sqlite3.connect(db_path)

    tables = db.execute("""
        SELECT name
        FROM sqlite_master
        WHERE type = 'table'
        AND name NOT LIKE 'sqlite_%'
        ORDER BY name
    """).fetchall()

    print("Database exists!")
    print("Total tables:", len(tables))
    print("\nTable names:")

    for table in tables:
        print("-", table[0])

    db.close()
