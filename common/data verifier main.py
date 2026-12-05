
import pandas as pd
from pathlib import Path

# Get the directory where main.py is located
base_folder = Path(__file__).resolve().parent

# Locate csv_files folder
folder = base_folder / "csv_files"

print("Searching in:", folder)

# Check whether folder exists
if not folder.exists():
    print("ERROR: csv_files folder not found!")
else:
    files = list(folder.glob("*.csv"))

    if not files:
        print("No CSV files found in the folder!")

    for file in files:
        print("\n" + "=" * 50)
        print("FILE:", file.name)

        df = pd.read_csv(
            file,
            nrows=5,
            encoding="utf-8-sig"
        )

        print("COLUMNS:", list(df.columns))
        print("SAMPLE DATA:")
        print(df.head())
