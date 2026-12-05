
import sqlite3
import pandas as pd
from pathlib import Path

# ============================================================
# 1. PROJECT PATHS
# ============================================================

# Script is stored inside the LLP folder
BASE_FOLDER = Path(__file__).resolve().parent.parent

DATABASE_FOLDER = BASE_FOLDER / "database"
DB_FILE = DATABASE_FOLDER / "Company_Database.db"

INPUT_FOLDER = BASE_FOLDER / "new_data"

TABLE_NAME = "master_data"

# Possible LLP identifier column names
LLP_IDENTIFIER_COLUMNS = [
    "LLP",
    "LLPIN",
    "LLP Identification Number",
    "LLP Identification No"
]


# ============================================================
# 2. HELPER FUNCTIONS
# ============================================================

def quote_identifier(name):
    """Safely quote SQLite table and column names."""
    return '"' + str(name).replace('"', '""') + '"'


def normalize_column(name):
    """Normalize column names for comparison."""
    return str(name).strip().casefold().replace("_", "").replace(" ", "")


def normalize_value(value):
    """Normalize LLP identifiers."""
    if pd.isna(value):
        return ""
    return str(value).strip().upper()


def find_identifier_column(columns):

    column_lookup = {
        normalize_column(column): column
        for column in columns
    }

    for candidate in LLP_IDENTIFIER_COLUMNS:
        key = normalize_column(candidate)

        if key in column_lookup:
            return column_lookup[key]

    return None


def read_csv_file(file):

    try:
        return pd.read_csv(
            file,
            dtype=str,
            encoding="utf-8-sig"
        ).fillna("")

    except UnicodeDecodeError:
        return pd.read_csv(
            file,
            dtype=str,
            encoding="latin1"
        ).fillna("")


# ============================================================
# 3. CHECK REQUIRED FILES
# ============================================================

def main():

    print("=" * 65)
    print("LLP DATABASE UPDATE STARTED")
    print("=" * 65)

    if not DB_FILE.is_file():
        raise FileNotFoundError(
            f"Database not found: {DB_FILE}"
        )

    if not INPUT_FOLDER.is_dir():
        raise FileNotFoundError(
            f"Input folder not found: {INPUT_FOLDER}"
        )

    files = sorted(INPUT_FOLDER.glob("*.csv"))

    if not files:
        print("No new CSV files found.")
        return

    print("Database:", DB_FILE)
    print("Input folder:", INPUT_FOLDER)
    print("CSV files found:", len(files))


    # ========================================================
    # 4. CONNECT TO DATABASE
    # ========================================================

    conn = sqlite3.connect(str(DB_FILE))

    try:

        # Check whether master_data exists
        table = conn.execute(
            """
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
              AND name = ?
            """,
            (TABLE_NAME,)
        ).fetchone()

        if table is None:
            raise ValueError(
                f"Table '{TABLE_NAME}' not found in database."
            )

        # Read database columns
        table_info = conn.execute(
            f"PRAGMA table_info({quote_identifier(TABLE_NAME)})"
        ).fetchall()

        db_columns = [row[1] for row in table_info]

        # Detect identifier column
        db_identifier = find_identifier_column(db_columns)

        if db_identifier is None:
            raise ValueError(
                "LLP identifier column not found in database.\n"
                f"Available columns: {db_columns}"
            )

        print("\nLLP identifier column:", db_identifier)

        # Existing LLP identifiers
        existing_values = conn.execute(
            f"""
            SELECT {quote_identifier(db_identifier)}
            FROM {quote_identifier(TABLE_NAME)}
            """
        ).fetchall()

        existing_llps = {
            normalize_value(row[0])
            for row in existing_values
            if normalize_value(row[0])
        }

        print("Existing unique LLP identifiers:", len(existing_llps))


        # ====================================================
        # 5. PROCESS CSV FILES
        # ====================================================

        total_records = 0
        added_records = 0
        duplicate_records = 0
        invalid_records = 0

        new_identifiers = set()

        # Map database columns for case-insensitive matching
        db_column_lookup = {
            normalize_column(column): column
            for column in db_columns
        }

        quoted_columns = ", ".join(
            quote_identifier(column)
            for column in db_columns
        )

        placeholders = ", ".join(
            "?" for _ in db_columns
        )

        insert_query = (
            f"INSERT INTO {quote_identifier(TABLE_NAME)} "
            f"({quoted_columns}) VALUES ({placeholders})"
        )

        # Use a transaction so a failed import can be rolled back
        with conn:

            for file in files:

                print("\n" + "-" * 60)
                print("Reading:", file.name)

                df = read_csv_file(file)

                total_records += len(df)

                # Find LLP identifier in CSV
                csv_identifier = find_identifier_column(df.columns)

                if csv_identifier is None:
                    print("LLP identifier column missing. Skipping file.")
                    invalid_records += len(df)
                    continue

                print("CSV identifier column:", csv_identifier)

                # Prepare rows for insertion
                rows_to_insert = []

                file_added = 0
                file_duplicates = 0

                for _, row in df.iterrows():

                    identifier = normalize_value(
                        row[csv_identifier]
                    )

                    if not identifier:
                        invalid_records += 1
                        continue

                    # Skip duplicates in database or current import
                    if (
                        identifier in existing_llps
                        or identifier in new_identifiers
                    ):
                        duplicate_records += 1
                        file_duplicates += 1
                        continue

                    # Match CSV columns to database columns
                    record = {column: "" for column in db_columns}

                    for csv_column in df.columns:

                        db_column = db_column_lookup.get(
                            normalize_column(csv_column)
                        )

                        if db_column is not None:
                            record[db_column] = row[csv_column]

                    # Ensure the detected identifier is populated
                    record[db_identifier] = identifier

                    # Add source filename if database supports it
                    source_column = db_column_lookup.get(
                        normalize_column("Source_File")
                    )

                    if source_column:
                        record[source_column] = file.name

                    rows_to_insert.append(
                        tuple(record[column] for column in db_columns)
                    )

                    new_identifiers.add(identifier)
                    existing_llps.add(identifier)

                # Insert records in batches
                for start in range(0, len(rows_to_insert), 10000):

                    batch = rows_to_insert[start:start + 10000]

                    conn.executemany(
                        insert_query,
                        batch
                    )

                    file_added += len(batch)

                added_records += file_added

                print("Records read:", len(df))
                print("Records added:", file_added)
                print("Duplicates skipped:", file_duplicates)

        # ====================================================
        # 6. FINAL SUMMARY
        # ====================================================

        final_count = conn.execute(
            f"SELECT COUNT(*) FROM {quote_identifier(TABLE_NAME)}"
        ).fetchone()[0]

        print("\n" + "=" * 65)
        print("LLP DATABASE UPDATE COMPLETED")
        print("=" * 65)

        print("Total records processed:", total_records)
        print("Records added:", added_records)
        print("Duplicates skipped:", duplicate_records)
        print("Invalid records skipped:", invalid_records)
        print("Total database records:", final_count)

        print("\nDatabase:", DB_FILE)

    finally:
        conn.close()


# ============================================================
# 7. EXECUTION
# ============================================================

if __name__ == "__main__":

    try:
        main()

    except Exception as error:

        print("\nLLP DATABASE UPDATE FAILED")
        print("Error type:", type(error).__name__)
        print("Error:", error)

        raise
