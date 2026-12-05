import sqlite3
import pandas as pd
from pathlib import Path
from rapidfuzz import process, fuzz, utils

BASE_FOLDER = Path(__file__).resolve().parent
DB_FILE = BASE_FOLDER / "database" / "Company_Database.db"
INPUT_FILE = BASE_FOLDER / "output" / "LLP_Search.xlsx"
OUTPUT_FILE = BASE_FOLDER / "output" / "LLP_Fuzzy_Search_Results.xlsx"

MAX_SEARCH_RECORDS = 10000
THRESHOLD = 75
TOP_MATCHES = 1
SQL_BATCH_SIZE = 500


def main():
    if not DB_FILE.is_file():
        raise FileNotFoundError(f"Database file not found: {DB_FILE}")
    if not INPUT_FILE.is_file():
        raise FileNotFoundError(f"Input Excel file not found: {INPUT_FILE}")

    print("Connecting to LLP database...")
    conn = sqlite3.connect(str(DB_FILE))

    try:
        print("Reading LLP search Excel...")
        search_df = pd.read_excel(INPUT_FILE, dtype=str)

        if "LLP Name" not in search_df.columns:
            raise ValueError("LLP Name column missing in Excel")

        input_row_count = len(search_df)
        search_df = search_df.head(MAX_SEARCH_RECORDS).copy()
        search_df["LLP Name"] = search_df["LLP Name"].fillna("").str.strip()
        search_names = search_df.loc[search_df["LLP Name"].ne(""), "LLP Name"].tolist()
        total = len(search_names)

        print(f"Input rows in Excel: {input_row_count:,}")
        print(f"LLP names selected for search: {total:,}")

        print("\nLoading LLP names from database...")
        llp_df = pd.read_sql_query(
            """
            SELECT DISTINCT "LLP Name"
            FROM master_data
            WHERE "LLP Name" IS NOT NULL
              AND TRIM("LLP Name") <> ''
            """,
            conn
        )
        llp_names = llp_df["LLP Name"].astype(str).tolist()
        if not llp_names:
            raise ValueError("No LLP names found in master_data.")
        print(f"Unique LLP names in database: {len(llp_names):,}")

        print("\nStarting fuzzy search...")
        match_rows = []
        not_found = []

        for index, search_name in enumerate(search_names, start=1):
            if index == 1 or index % 100 == 0 or index == total:
                print(f"Searching {index:,}/{total:,}: {search_name}")

            matches = process.extract(
                search_name,
                llp_names,
                scorer=fuzz.WRatio,
                processor=utils.default_process,
                limit=TOP_MATCHES,
                score_cutoff=THRESHOLD
            )

            if not matches:
                not_found.append({"Search_Name": search_name})
                continue

            for matched_name, score, _ in matches:
                match_rows.append({
                    "Search_Name": search_name,
                    "Matched_Name": matched_name,
                    "Match_Score": score,
                    "Match_Type": "Exact" if score == 100 else "Fuzzy"
                })

        print("\nRetrieving complete LLP records...")
        if match_rows:
            match_details = pd.DataFrame(match_rows)
            matched_names = match_details["Matched_Name"].drop_duplicates().tolist()
            fetched_frames = []

            for start in range(0, len(matched_names), SQL_BATCH_SIZE):
                batch_names = matched_names[start:start + SQL_BATCH_SIZE]
                placeholders = ",".join("?" for _ in batch_names)
                query = (
                    'SELECT * FROM master_data '
                    'WHERE "LLP Name" IN (' + placeholders + ')'
                )
                records = pd.read_sql_query(query, conn, params=batch_names)
                if not records.empty:
                    fetched_frames.append(records)

                fetched_count = min(start + len(batch_names), len(matched_names))
                print(f"Fetched matched LLP names: {fetched_count:,}/{len(matched_names):,}")

            if fetched_frames:
                database_records = pd.concat(fetched_frames, ignore_index=True)
                final_df = match_details.merge(
                    database_records,
                    left_on="Matched_Name",
                    right_on="LLP Name",
                    how="left"
                )
            else:
                final_df = pd.DataFrame()
        else:
            final_df = pd.DataFrame()

        not_found_df = pd.DataFrame(not_found)

        summary_df = pd.DataFrame([
            {"Particulars": "Input rows in Excel", "Count": input_row_count},
            {"Particulars": "Maximum rows configured", "Count": MAX_SEARCH_RECORDS},
            {"Particulars": "Non-blank LLP names searched", "Count": total},
            {"Particulars": "Search names matched", "Count": len(match_rows)},
            {"Particulars": "Search names not found", "Count": len(not_found_df)},
            {"Particulars": "Database records exported", "Count": len(final_df)},
            {"Particulars": "Fuzzy threshold", "Count": THRESHOLD},
            {"Particulars": "Top matches per search", "Count": TOP_MATCHES}
        ])

        print("\nExporting results to Excel...")
        with pd.ExcelWriter(OUTPUT_FILE, engine="openpyxl") as writer:
            final_df.to_excel(writer, sheet_name="Matched LLPs", index=False)
            not_found_df.to_excel(writer, sheet_name="Not Found", index=False)
            summary_df.to_excel(writer, sheet_name="Summary", index=False)

        print("\n========== LLP FUZZY SEARCH COMPLETED ==========")
        print(f"Input rows in Excel: {input_row_count:,}")
        print(f"LLP names searched: {total:,}")
        print(f"Matched search names: {len(match_rows):,}")
        print(f"Not found: {len(not_found_df):,}")
        print(f"Database records exported: {len(final_df):,}")
        print("Output:", OUTPUT_FILE)

    finally:
        conn.close()


if __name__ == "__main__":
    main()
