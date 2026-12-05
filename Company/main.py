
import pandas as pd
import sqlite3
from pathlib import Path

# 1. Define paths
base_folder = Path(__file__).resolve().parent.parent

csv_file = base_folder / "output" / "Master_Combined.csv"

db_folder = base_folder / "database"
db_folder.mkdir(exist_ok=True)

db_file = db_folder / "Company_Database.db"

# 2. Read master CSV
print("Reading master CSV...")

df = pd.read_csv(
    csv_file,
    dtype=str,
    encoding="utf-8-sig"
).fillna("")

print("Total records:", len(df))

# 3. Connect to SQLite
conn = sqlite3.connect(db_file)

# 4. Import CSV into database
print("Importing records into SQLite...")

df.to_sql(
    "master_data",
    conn,
    if_exists="replace",
    index=False,
    chunksize=10000
)

# 5. Create indexes for faster searching
columns = list(df.columns)

def find_column(possible_names):
    for col in columns:
        normalized = col.strip().lower().replace(" ", "").replace("_", "")
        if normalized in possible_names:
            return col
    return None

cin_column = find_column({"cin", "corporateidentificationnumber"})

name_column = find_column({
    "companyname",
    "name",
    "company"
})

if cin_column:
    conn.execute(
        f'CREATE INDEX IF NOT EXISTS idx_cin ON master_data ("{cin_column}")'
    )
    print("CIN index created:", cin_column)

if name_column:
    conn.execute(
        f'CREATE INDEX IF NOT EXISTS idx_name ON master_data ("{name_column}")'
    )
    print("Company name index created:", name_column)

conn.commit()

# 6. Verify database
cursor = conn.cursor()

cursor.execute("SELECT COUNT(*) FROM master_data")
total = cursor.fetchone()[0]

print("\n========== DATABASE CREATED ==========")
print("Database:", db_file)
print("Total records:", total)
print("Total columns:", len(columns))

print("\nAvailable columns:")
for col in columns:
    print("-", col)

conn.close()
