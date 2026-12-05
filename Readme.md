# LLP Fuzzy Search & Database Verification

A Python-based application for searching and matching Limited Liability Partnership (LLP) names against a locally stored SQLite database using fuzzy string matching.

## Project Overview

This project uses Pandas, SQLite and RapidFuzz to identify LLP names that closely match search terms provided through an Excel input file.

It retrieves complete matching LLP records and exports the results into an Excel workbook.

## Features

- Searches LLP names from Excel input.
- Uses RapidFuzz for fuzzy name matching.
- Supports up to 10,000 search records.
- Configurable matching threshold.
- Retrieves complete LLP records from SQLite.
- Identifies exact and fuzzy matches.
- Separates unmatched LLP names.
- Exports matched results, unmatched records and search summaries into Excel.
- Uses SQL batching for retrieving matched records.

## Technologies Used

- Python
- SQLite
- Pandas
- RapidFuzz
- OpenPyXL

## Installation

```bash
git clone https://github.com/YOUR_USERNAME/LLP-Fuzzy-Search.git
cd LLP-Fuzzy-Search
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

## Project Configuration

The main search script expects:

- Database: `database/Company_Database.db`
- Input Excel: `output/LLP_Search.xlsx`
- Output Excel: `output/LLP_Fuzzy_Search_Results.xlsx`

These files must be supplied locally and are not included in this repository.

## Search Configuration

The current script uses the following settings:

| Parameter | Value |
|---|---:|
| Maximum search records | 10,000 |
| Match threshold | 75 |
| Top matches per search | 1 |
| SQL batch size | 500 |

## How to Run

```bash
python search_bulk_LLP_10000.py
```

Make sure the required database and input Excel file are available in their configured locations.

## Output

The generated Excel workbook contains:

1. Matched LLPs
2. Not Found
3. Summary

## Data Privacy

The SQLite database and company input/output files are excluded from GitHub. Users must provide their own authorized data files.

## Author

Vishal
