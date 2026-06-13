# Data Asset Metadata Extraction and Cataloging Tool

This project contains a Python-based metadata extraction tool that scans a directory of tabular public data assets and generates:

- `data_catalog.json` or `data_catalog.csv`: a structured metadata catalog
- `summary_report.txt`: a human-readable summary of the cataloged assets

The sample deliverable includes five public data assets across three core file types: CSV, JSON, and Excel.

## Project Contents

- `metadata_extractor.py`: main extraction and cataloging script
- `sample_data/`: downloaded public data assets used for the submission
- `data_catalog.json`: generated metadata catalog for the sample assets
- `summary_report.txt`: generated catalog summary
- `requirements.txt`: Python dependencies for the core workflow

## Supported File Types

The script supports these data asset types:

- `.csv`
- `.tsv`
- `.json`
- `.jsonl`
- `.ndjson`
- `.xlsx`
- `.xls`
- `.parquet` if `pyarrow` or `fastparquet` is installed

## Sample Public Data Assets Included

The included sample data files were downloaded from public GitHub-hosted data collections:

1. `seattle-weather.csv`
   Source: `https://raw.githubusercontent.com/vega/vega-datasets/main/data/seattle-weather.csv`
2. `usa-states.csv`
   Source: `https://raw.githubusercontent.com/plotly/datasets/master/2014_usa_states.csv`
3. `cars.json`
   Source: `https://raw.githubusercontent.com/vega/vega-datasets/main/data/cars.json`
4. `barley.json`
   Source: `https://raw.githubusercontent.com/vega/vega-datasets/main/data/barley.json`
5. `test1.xlsx`
   Source: `https://raw.githubusercontent.com/pandas-dev/pandas/main/pandas/tests/io/data/excel/test1.xlsx`

## Installation

Use Python 3.10+.

```bash
pip install -r requirements.txt
```

Optional for Parquet support:

```bash
pip install pyarrow
```

## Usage

From the project directory:

```bash
python metadata_extractor.py
```

This runs the tool against `sample_data/` and creates:

- `data_catalog.json`
- `summary_report.txt`

You can also point the tool at a different directory and choose either JSON or CSV catalog output:

```bash
python metadata_extractor.py --input-dir path/to/data --catalog-output custom_catalog.json --summary-output custom_summary.txt
```

```bash
python metadata_extractor.py --input-dir path/to/data --catalog-output custom_catalog.csv --summary-output custom_summary.txt
```

## Metadata Captured Per Asset

Each catalog entry includes more than eight metadata attributes. The main fields are:

- `file_name`
- `file_stem`
- `relative_path`
- `file_extension`
- `file_type`
- `file_size_bytes`
- `file_size_kb`
- `created_at`
- `modified_at`
- `row_count`
- `column_count`
- `column_names`
- `data_types`
- `missing_value_counts`
- `non_null_counts`
- `categorical_distinct_counts`

Some file types may add format-specific fields. For example, Excel files include worksheet metadata and JSON files include a basic JSON structure note.

## Catalog Structure

When the catalog is written as JSON, the file has this structure:

```json
{
  "generated_at": "2026-06-12T12:00:00",
  "input_directory": "C:/path/to/data",
  "asset_count": 5,
  "assets": [
    {
      "file_name": "example.csv",
      "file_extension": ".csv",
      "row_count": 100,
      "column_count": 6,
      "column_names": ["a", "b", "c"],
      "data_types": {"a": "int64", "b": "object"},
      "categorical_distinct_counts": {"b": 4}
    }
  ]
}
```

When the catalog is written as CSV, nested fields such as `column_names` and `data_types` are stored as JSON strings in the relevant columns.

## Summary Report Contents

`summary_report.txt` includes aggregated insights such as:

- total assets processed
- file type distribution
- most common file type
- average and median file size
- average rows and columns per asset
- largest, widest, and tallest assets
- most frequently observed column names
- a per-asset overview

## Notes

- The tool recursively scans the input directory for supported file types.
- On Windows, `created_at` is based on file creation time. On Unix-like systems, the underlying timestamp may represent inode change time instead.
