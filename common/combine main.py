
import pandas as pd
from pathlib import Path

# 1. Get project folder
base_folder = Path(__file__).resolve().parent

# 2. Locate CSV folder
input_folder = base_folder / "csv_files"

# 3. Create output folder
output_folder = base_folder / "output"
output_folder.mkdir(exist_ok=True)

# 4. Find all CSV files
files = list(input_folder.glob("*.csv"))

print("Total CSV files found:", len(files))

# 5. Create an empty list
dataframes = []

# 6. Read every CSV file
for file in files:

    print("Reading:", file.name)

    df = pd.read_csv(
        file,
        dtype=str,
        encoding="utf-8-sig"
    )

    # Add source filename
    df["Source_File"] = file.name

    dataframes.append(df)

# 7. Combine all files
master_df = pd.concat(
    dataframes,
    ignore_index=True,
    sort=False
)

# 8. Save combined CSV
output_file = output_folder / "Master_Combined.csv"

master_df.to_csv(
    output_file,
    index=False,
    encoding="utf-8-sig"
)

# 9. Display results
print("\n========== COMPLETED ==========")
print("Total files:", len(files))
print("Total records:", len(master_df))
print("Total columns:", len(master_df.columns))
print("Output saved at:", output_file)
