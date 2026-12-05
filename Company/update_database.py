
import pandas as pd
import sqlite3
from pathlib import Path

# 1. Define paths
base_folder = Path(__file__).resolve().parent.parent

input_folder = base_folder / "new_data"
db_file = base_folder / "database" / "Company_Database.db"

# 2. Check database
if not db_file.exists():
    print("Database not found!")
    exit()

# 3. Connect to database
conn = sqlite3.connect(db_file)

# 4. Get existing CIN numbers
existing_cins = set(
    row[0] for row in conn.execute(
        'SELECT "CIN" FROM master_data'
    ).fetchall()
)

# 5. Find new CSV files
files = list(input_folder.glob("*.csv"))

if not files:
    print("No new CSV files found!")
    conn.close()
    exit()

total_records = 0
added_records = 0
skipped_records = 0

# 6. Process each CSV
for file in files:

    print("\nReading:", file.name)

    df = pd.read_csv(
        file,
        dtype=str,
        encoding="utf-8-sig"
    ).fillna("")

    # Check required column
    if "CIN" not in df.columns:
        print("CIN column missing. Skipping:", file.name)
        continue

    df["Source_File"] = file.name

    total_records += len(df)

    # Remove duplicate CIN within the new file
    df = df.drop_duplicates(subset=["CIN"])

    # Filter existing CINs
    new_df = df[~df["CIN"].isin(existing_cins)].copy()

    skipped_records += len(df) - len(new_df)

    if not new_df.empty:

        # Add new records to existing table
        new_df.to_sql(
            "master_data",
            conn,
            if_exists="append",
            index=False,
            chunksize=10000
        )

        added_records += len(new_df)

        existing_cins.update(new_df["CIN"].tolist())

    print("Records found:", len(df))
    print("New records:", len(new_df))

# 7. Save changes
conn.commit()

print("\n========== DATABASE UPDATED ==========")
print("Total records processed:", total_records)
print("Records added:", added_records)
print("Duplicates skipped:", skipped_records)

final_count = conn.execute(
    "SELECT COUNT(*) FROM master_data"
).fetchone()[0]

print("Total database records:", final_count)

conn.close()
