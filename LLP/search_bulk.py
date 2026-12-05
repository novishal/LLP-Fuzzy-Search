
import sqlite3
import pandas as pd
from pathlib import Path
from rapidfuzz import process, fuzz, utils

# ==================================================
# 1. FILE PATHS
# ==================================================

base_folder = Path(__file__).resolve().parent.parent

db_file = base_folder / "database" / "Company_Database.db"

input_file = base_folder / "output" / "LLP_Search.xlsx"

output_file = base_folder / "output" / "LLP_Fuzzy_Search_Results.xlsx"


# ==================================================
# 2. CONNECT TO DATABASE
# ==================================================

print("Connecting to LLP database...")

conn = sqlite3.connect(db_file)


# ==================================================
# 3. READ INPUT EXCEL
# ==================================================

print("Reading LLP search Excel...")

search_df = pd.read_excel(input_file, dtype=str)

if "LLP Name" not in search_df.columns:
    raise ValueError("LLP Name column missing in Excel")


# ==================================================
# 4. LOAD LLP NAMES FROM DATABASE
# ==================================================

print("Loading LLP names from database...")

llp_df = pd.read_sql_query(
    '''
    SELECT DISTINCT "LLP Name"
    FROM master_data
    WHERE "LLP Name" IS NOT NULL
    AND TRIM("LLP Name") != ""
    ''',
    conn
)

llp_names = llp_df["LLP Name"].astype(str).tolist()

print("Database LLP names:", len(llp_names))


# ==================================================
# 5. PREPARE RESULT LISTS
# ==================================================

all_results = []
not_found = []


# ==================================================
# 6. FUZZY SEARCH SETTINGS
# ==================================================

THRESHOLD = 75
TOP_MATCHES = 1


# ==================================================
# 7. SEARCH EACH LLP
# ==================================================

total = len(search_df)

for index, row in enumerate(search_df.iterrows(), start=1):

    search_name = str(row[1]["LLP Name"]).strip()

    if not search_name or search_name.lower() == "nan":
        continue

    print(f"Searching {index}/{total}: {search_name}")

    # Find closest matching LLP name
    matches = process.extract(
        search_name,
        llp_names,
        scorer=fuzz.WRatio,
        processor=utils.default_process,
        limit=TOP_MATCHES,
        score_cutoff=THRESHOLD
    )

    if not matches:

        not_found.append({
            "Search_Name": search_name
        })

        continue

    # ==================================================
    # 8. RETRIEVE COMPLETE LLP RECORDS
    # ==================================================

    for matched_name, score, match_index in matches:

        query = """
        SELECT *
        FROM master_data
        WHERE "LLP Name" = ?
        """

        records = pd.read_sql_query(
            query,
            conn,
            params=(matched_name,)
        )

        if not records.empty:

            records.insert(0, "Search_Name", search_name)
            records.insert(1, "Matched_Name", matched_name)
            records.insert(2, "Match_Score", score)

            records["Match_Type"] = (
                "Exact" if score == 100 else "Fuzzy"
            )

            all_results.append(records)


# ==================================================
# 9. COMBINE RESULTS
# ==================================================

if all_results:
    final_df = pd.concat(
        all_results,
        ignore_index=True
    )
else:
    final_df = pd.DataFrame()

not_found_df = pd.DataFrame(not_found)


# ==================================================
# 10. EXPORT RESULTS TO EXCEL
# ==================================================

print("\nExporting results to Excel...")

with pd.ExcelWriter(
    output_file,
    engine="openpyxl"
) as writer:

    final_df.to_excel(
        writer,
        sheet_name="Matched LLPs",
        index=False
    )

    not_found_df.to_excel(
        writer,
        sheet_name="Not Found",
        index=False
    )


# ==================================================
# 11. SUMMARY
# ==================================================

print("\n========== LLP FUZZY SEARCH COMPLETED ==========")

print("LLPs searched:", total)
print("Matched records:", len(final_df))
print("Not found:", len(not_found_df))

print("Output:", output_file)

conn.close()
