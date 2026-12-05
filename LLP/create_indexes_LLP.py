import sqlite3
import re
from pathlib import Path


# ============================================================
# 1. PROJECT AND DATABASE PATH
# ============================================================

# Save this script directly inside the COS Project folder.
BASE_FOLDER = Path(__file__).resolve().parent

# Expected structure:
# COS Project/
#   csv_files/
#   database/
#       Company_Database.db
#   new_data/
#   output/
#   create_indexes.py

DATABASE_FOLDER = BASE_FOLDER / "database"
DB_FILE = DATABASE_FOLDER / "Company_Database.db"

TABLE_NAME = "master_data"

# Your table contains LLP identifiers and LLP names, not CIN/company name.
# These are the primary columns indexed for record lookup.
INDEX_COLUMNS = [
    "LLP",
    "LLP Name",
]

# Optional columns to index if you frequently filter/search by them.
# Add any of these only if they are used regularly in your queries.
OPTIONAL_INDEX_COLUMNS = [
    # "Incorporation Date",
    # "District",
    # "State",
    # "Pin code",
    # "Email id",
    # "Source_File",
]


def quote_identifier(value):
    """Safely quote a SQLite table, column, or index identifier."""
    return '"' + str(value).replace('"', '""') + '"'


def main():

    print("=" * 65)
    print("LLP DATABASE INDEX CREATION")
    print("=" * 65)

    print("\nProject folder:", BASE_FOLDER)
    print("Database file:", DB_FILE)

    # ========================================================
    # 2. CHECK DATABASE FILE
    # ========================================================

    if not DATABASE_FOLDER.is_dir():
        raise FileNotFoundError(
            f"Database folder not found: {DATABASE_FOLDER}"
        )

    if not DB_FILE.is_file():
        raise FileNotFoundError(
            "Database file not found. Expected location:\n"
            f"{DB_FILE}\n"
            "Check the database filename and folder."
        )

    # ========================================================
    # 3. CONNECT TO DATABASE
    # ========================================================

    connection = sqlite3.connect(str(DB_FILE))

    try:
        table_result = connection.execute(
            """
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
              AND name = ?
            """,
            (TABLE_NAME,)
        ).fetchone()

        if table_result is None:
            available_tables = connection.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table'
                  AND name NOT LIKE 'sqlite_%'
                """
            ).fetchall()

            raise ValueError(
                f"Table '{TABLE_NAME}' was not found. "
                f"Available tables: {[row[0] for row in available_tables]}"
            )

        print("\nDatabase connected successfully.")
        print("Table found:", TABLE_NAME)

        # ====================================================
        # 4. READ TABLE COLUMNS
        # ====================================================

        columns = connection.execute(
            f"PRAGMA table_info({quote_identifier(TABLE_NAME)})"
        ).fetchall()

        column_names = [row[1] for row in columns]

        print("\nColumns in master_data:")
        for column in column_names:
            print(" -", column)

        # Case-insensitive column matching.
        actual_columns = {
            column.strip().casefold(): column
            for column in column_names
        }

        # ====================================================
        # 5. CREATE INDEXES
        # ====================================================

        columns_to_index = INDEX_COLUMNS + OPTIONAL_INDEX_COLUMNS

        print("\nCreating indexes...")

        created_count = 0
        skipped_columns = []

        for requested_column in columns_to_index:

            actual_column = actual_columns.get(
                requested_column.strip().casefold()
            )

            if actual_column is None:
                print("Column not found:", requested_column)
                skipped_columns.append(requested_column)
                continue

            # Produce a stable index name based on the actual column.
            index_suffix = re.sub(
                r"[^a-zA-Z0-9_]",
                "_",
                actual_column.lower()
            )
            index_name = f"idx_master_data_{index_suffix}"

            connection.execute(
                f"CREATE INDEX IF NOT EXISTS "
                f"{quote_identifier(index_name)} "
                f"ON {quote_identifier(TABLE_NAME)} "
                f"({quote_identifier(actual_column)})"
            )

            print("Index created/verified:", actual_column)
            created_count += 1

        connection.commit()

        # ====================================================
        # 6. DISPLAY INDEXES
        # ====================================================

        indexes = connection.execute(
            f"PRAGMA index_list({quote_identifier(TABLE_NAME)})"
        ).fetchall()

        print("\nIndexes currently present on master_data:")

        if indexes:
            for index in indexes:
                print(" -", index[1])
        else:
            print("No indexes found.")

        # ====================================================
        # 7. FINAL STATUS
        # ====================================================

        print("\n" + "=" * 65)
        print("INDEXING COMPLETED")
        print("=" * 65)
        print("Database:", DB_FILE)
        print("Table:", TABLE_NAME)
        print("Indexes created/verified:", created_count)

        if skipped_columns:
            print("Optional/missing columns skipped:", skipped_columns)

        print(
            "\nNote: Index creation does not insert, update, or delete "
            "any LLP records."
        )

    finally:
        connection.close()


# ============================================================
# 8. EXECUTION
# ============================================================

if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("\n" + "=" * 65)
        print("INDEX CREATION FAILED")
        print("=" * 65)
        print("Error type:", type(error).__name__)
        print("Error message:", error)
        raise
