
import sqlite3
import pandas as pd
from pathlib import Path

base_folder = Path(__file__).resolve().parent.parent

db_file = base_folder / "database" / "Company_Database.db"

conn = sqlite3.connect(db_file)

# Fetch first 10 records
query = """
SELECT *
FROM master_data
LIMIT 10
"""

df = pd.read_sql_query(query, conn)

print(df)

conn.close()
