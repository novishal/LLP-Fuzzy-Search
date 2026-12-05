
import os
import glob
import sqlite3
import re
import pandas as pd

# ==================================================
# 1. EXACT PROJECT PATHS
# ==================================================

BASE_PATH = os.path.dirname(os.path.abspath(__file__))

CSV_FOLDER = os.path.join(BASE_PATH, "csv_files")
NEW_DATA_FOLDER = os.path.join(BASE_PATH, "new_data")
DB_PATH = os.path.join(BASE_PATH, "database", "Company_Database.db")
OUTPUT_FOLDER = os.path.join(BASE_PATH, "output")

REPORT_PATH = os.path.join(
    OUTPUT_FOLDER, "Database_Verification_Report.xlsx"
)

os.makedirs(OUTPUT_FOLDER, exist_ok=True)

KEY_NAMES = [
    "LLP",
    "LLPIN",
    "LLP Identification Number",
    "LLP Identification No"
]


# ==================================================
# 2. NORMALIZATION
# ==================================================

def normalize_column(value):
    return re.sub(r"[^a-z0-9]", "", str(value).lower())


def normalize_value(value):
    if pd.isna(value):
        return ""
    return str(value).strip().upper()


def find_key_column(df):

    columns = {
        normalize_column(c): c
        for c in df.columns
        if not str(c).startswith("_")
    }

    for key in KEY_NAMES:
        if normalize_column(key) in columns:
            return columns[normalize_column(key)]

    return None


# ==================================================
# 3. READ CSV FILES
# ==================================================

def read_csv_folder(folder, exclude_format=False):

    all_data = []

    files = sorted(glob.glob(os.path.join(folder, "*.csv")))

    for file in files:

        filename = os.path.basename(file)

        if exclude_format and filename.lower().startswith("format"):
            continue

        try:
            try:
                df = pd.read_csv(
                    file, dtype=str, encoding="utf-8-sig",
                    low_memory=False
                )
            except UnicodeDecodeError:
                df = pd.read_csv(
                    file, dtype=str, encoding="latin1",
                    low_memory=False
                )

            df.columns = df.columns.astype(str).str.strip()
            df["_source_file"] = filename

            all_data.append(df)

            print(f"CSV Loaded: {filename} | Rows: {len(df)}")

        except Exception as e:
            print(f"CSV ERROR: {filename} | {e}")

    if not all_data:
        return pd.DataFrame()

    return pd.concat(all_data, ignore_index=True, sort=False)


# ==================================================
# 4. READ EXCEL FILES
# ==================================================

def read_excel_folder(folder):

    all_data = []

    files = (
        glob.glob(os.path.join(folder, "*.xlsx"))
        + glob.glob(os.path.join(folder, "*.xls"))
    )

    for file in files:

        if os.path.abspath(file) == os.path.abspath(REPORT_PATH):
            continue

        try:
            sheets = pd.read_excel(
                file, sheet_name=None, dtype=str
            )

            for sheet, df in sheets.items():

                if df.empty:
                    continue

                df.columns = df.columns.astype(str).str.strip()
                df["_source_file"] = os.path.basename(file) + " | " + sheet

                all_data.append(df)

                print(
                    f"Excel Loaded: {os.path.basename(file)} "
                    f"| Sheet: {sheet} | Rows: {len(df)}"
                )

        except Exception as e:
            print(f"EXCEL ERROR: {file} | {e}")

    if not all_data:
        return pd.DataFrame()

    return pd.concat(all_data, ignore_index=True, sort=False)


# ==================================================
# 5. READ SQLITE DATABASE
# ==================================================

def read_database():

    print("\nCONNECTING TO DATABASE...")

    if not os.path.isfile(DB_PATH):
        raise FileNotFoundError(
            f"Database not found: {DB_PATH}"
        )

    print("Database found:", DB_PATH)

    conn = sqlite3.connect(DB_PATH)

    try:
        tables = pd.read_sql_query(
            """
            SELECT name
            FROM sqlite_master
            WHERE type='table'
            AND name NOT LIKE 'sqlite_%'
            """,
            conn
        )

        print("Database tables:", tables["name"].tolist())

        all_data = []

        for table in tables["name"]:

            safe_table = '"' + table.replace('"', '""') + '"'

            df = pd.read_sql_query(
                f"SELECT * FROM {safe_table}", conn
            )

            if df.empty:
                continue

            df.columns = df.columns.astype(str).str.strip()
            df["_source_file"] = "Database: " + table

            all_data.append(df)

            print(f"Database table: {table} | Rows: {len(df)}")

        if not all_data:
            return pd.DataFrame()

        return pd.concat(all_data, ignore_index=True, sort=False)

    finally:
        conn.close()


# ==================================================
# 6. PREPARE DATA
# ==================================================

def prepare_data(df, name):

    if df.empty:
        return df

    key_column = find_key_column(df)

    if key_column is None:
        raise ValueError(
            f"LLP/LLPIN column not found in {name}. "
            f"Columns: {list(df.columns)}"
        )

    print(f"\n{name}: Identifier column = {key_column}")

    df = df.copy()

    df["_MATCH_KEY"] = df[key_column].apply(normalize_value)

    blank = (df["_MATCH_KEY"] == "").sum()

    if blank:
        print(f"WARNING: {blank} blank identifiers in {name}")

    return df[df["_MATCH_KEY"] != ""].copy()


# ==================================================
# 7. COMPARE SOURCE WITH TARGET
# ==================================================

def compare_data(source, target, target_name):

    source_keys = set(source["_MATCH_KEY"])
    target_keys = set(target["_MATCH_KEY"])

    # Missing records
    missing = source[
        ~source["_MATCH_KEY"].isin(target_keys)
    ].copy()

    # Extra records
    extra = target[
        ~target["_MATCH_KEY"].isin(source_keys)
    ].copy()

    # Duplicates
    duplicates = target[
        target["_MATCH_KEY"].duplicated(keep=False)
    ].copy()

    # Match column names
    source_cols = {
        normalize_column(c): c
        for c in source.columns
        if not str(c).startswith("_")
    }

    target_cols = {
        normalize_column(c): c
        for c in target.columns
        if not str(c).startswith("_")
    }

    common = set(source_cols) & set(target_cols)

    # Ignore LLP identifier
    for key in KEY_NAMES:
        common.discard(normalize_column(key))

    source_unique = source.drop_duplicates(
        "_MATCH_KEY"
    ).set_index("_MATCH_KEY")

    target_unique = target.drop_duplicates(
        "_MATCH_KEY"
    ).set_index("_MATCH_KEY")

    mismatch_list = []

    for key in source_keys & target_keys:

        for col in common:

            source_col = source_cols[col]
            target_col = target_cols[col]

            source_value = normalize_value(
                source_unique.loc[key, source_col]
            )

            target_value = normalize_value(
                target_unique.loc[key, target_col]
            )

            if source_value != target_value:

                mismatch_list.append({
                    "LLP": key,
                    "Column": source_col,
                    "CSV Value": source_value,
                    "Target Value": target_value,
                    "Compared Against": target_name
                })

    mismatch = pd.DataFrame(mismatch_list)

    print(f"\nRESULT: {target_name}")
    print("Source unique records:", len(source_keys))
    print("Target unique records:", len(target_keys))
    print("Missing:", len(missing))
    print("Extra:", len(extra))
    print("Duplicates:", len(duplicates))
    print("Mismatches:", len(mismatch))

    return missing, extra, duplicates, mismatch


# ==================================================
# 8. MAIN PROGRAM
# ==================================================

def main():

    print("\n" + "=" * 60)
    print("LLP DATABASE VERIFICATION STARTED")
    print("=" * 60)

    # SOURCE DATA FIRST
    source = read_csv_folder(
        CSV_FOLDER,
        exclude_format=True
    )

    source = prepare_data(source, "CSV SOURCE")

    print("\nTOTAL SOURCE ROWS:", len(source))
    print("UNIQUE SOURCE LLP:", source["_MATCH_KEY"].nunique())

    # READ NEW DATA CSV + EXCEL
    new_csv = read_csv_folder(NEW_DATA_FOLDER)
    new_excel = read_excel_folder(NEW_DATA_FOLDER)

    new_data = pd.concat(
        [new_csv, new_excel],
        ignore_index=True,
        sort=False
    )

    # READ DATABASE
    database = read_database()

    # READ OUTPUT CSV + EXCEL
    output_csv = read_csv_folder(OUTPUT_FOLDER)
    output_excel = read_excel_folder(OUTPUT_FOLDER)

    output_data = pd.concat(
        [output_csv, output_excel],
        ignore_index=True,
        sort=False
    )

    # TARGETS
    targets = {
        "NEW_DATA": new_data,
        "DATABASE": database,
        "OUTPUT": output_data
    }

    report = {}

    # SOURCE DUPLICATES
    report["Source_Duplicates"] = source[
        source["_MATCH_KEY"].duplicated(keep=False)
    ].copy()

    summary = [{
        "Location": "CSV SOURCE",
        "Total Rows": len(source),
        "Unique LLP": source["_MATCH_KEY"].nunique()
    }]

    # COMPARE ALL TARGETS
    for name, target in targets.items():

        if target.empty:

            print(f"\nWARNING: {name} contains no records.")

            report["Missing_" + name] = source.copy()

            summary.append({
                "Location": name,
                "Total Rows": 0,
                "Unique LLP": 0
            })

            continue

        target = prepare_data(target, name)

        missing, extra, duplicates, mismatch = compare_data(
            source, target, name
        )

        report["Missing_" + name] = missing
        report["Extra_" + name] = extra
        report["Duplicates_" + name] = duplicates
        report["Mismatch_" + name] = mismatch

        summary.append({
            "Location": name,
            "Total Rows": len(target),
            "Unique LLP": target["_MATCH_KEY"].nunique()
        })

    # GENERATE EXCEL REPORT
    print("\nGENERATING REPORT...")

    with pd.ExcelWriter(REPORT_PATH, engine="openpyxl") as writer:

        pd.DataFrame(summary).to_excel(
            writer, sheet_name="Summary", index=False
        )

        for sheet, df in report.items():

            df = df.drop(
                columns=["_MATCH_KEY"],
                errors="ignore"
            )

            df.to_excel(
                writer,
                sheet_name=sheet[:31],
                index=False
            )

    # FINAL RESULTS
    print("\n" + "=" * 60)
    print("VERIFICATION COMPLETED")
    print("=" * 60)

    for name in targets:

        missing = report["Missing_" + name]

        if not missing.empty:

            print(f"\nERROR: {len(missing)} records missing in {name}")

            for key in missing["_MATCH_KEY"].head(20):
                print("Missing LLP:", key)

        else:
            print(f"\nSUCCESS: All source LLPs found in {name}")

    print("\nEXCEL REPORT:")
    print(REPORT_PATH)


# ==================================================
# 9. RUN
# ==================================================

if __name__ == "__main__":

    try:
        main()

    except Exception as e:

        print("\nVERIFICATION FAILED")
        print(type(e).__name__, ":", e)
