#!/usr/bin/env python3
"""Extract metadata from tabular data assets and build a simple catalog."""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from datetime import datetime
from pathlib import Path
from statistics import mean, median
from typing import Any

import pandas as pd
from pandas.api import types as ptypes


SUPPORTED_EXTENSIONS = {
    ".csv",
    ".json",
    ".jsonl",
    ".ndjson",
    ".parquet",
    ".tsv",
    ".xls",
    ".xlsx",
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Extract metadata from public data assets and generate a catalog.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--input-dir",
        default="sample_data",
        help="Directory containing data assets to catalog.",
    )
    parser.add_argument(
        "--catalog-output",
        default="data_catalog.json",
        help="Output file for the generated catalog (.json or .csv).",
    )
    parser.add_argument(
        "--summary-output",
        default="summary_report.txt",
        help="Output file for the generated summary report.",
    )
    return parser


def iso_timestamp(epoch_seconds: float) -> str:
    return datetime.fromtimestamp(epoch_seconds).isoformat(timespec="seconds")


def choose_json_table(payload: Any) -> pd.DataFrame:
    if isinstance(payload, list):
        if not payload:
            return pd.DataFrame()
        if all(isinstance(item, dict) for item in payload):
            return pd.json_normalize(payload)
        return pd.DataFrame({"value": payload})

    if isinstance(payload, dict):
        nested_record_lists = [
            value
            for value in payload.values()
            if isinstance(value, list) and value and all(isinstance(item, dict) for item in value)
        ]
        if nested_record_lists:
            return pd.json_normalize(max(nested_record_lists, key=len))
        return pd.json_normalize(payload)

    return pd.DataFrame({"value": [payload]})


def read_json_asset(path: Path) -> tuple[pd.DataFrame, dict[str, Any]]:
    text = path.read_text(encoding="utf-8")
    try:
        payload = json.loads(text)
        dataframe = choose_json_table(payload)
        return dataframe, {"json_structure": type(payload).__name__}
    except json.JSONDecodeError:
        dataframe = pd.read_json(path, lines=True)
        return dataframe, {"json_structure": "json_lines"}


def read_excel_asset(path: Path) -> tuple[pd.DataFrame, dict[str, Any]]:
    workbook = pd.ExcelFile(path)
    worksheet_name = workbook.sheet_names[0]
    dataframe = pd.read_excel(path, sheet_name=worksheet_name)
    return dataframe, {
        "worksheet_name": worksheet_name,
        "worksheet_names": workbook.sheet_names,
        "worksheet_count": len(workbook.sheet_names),
    }


def read_tabular_asset(path: Path) -> tuple[pd.DataFrame, dict[str, Any]]:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return pd.read_csv(path), {}
    if suffix == ".tsv":
        return pd.read_csv(path, sep="\t"), {}
    if suffix in {".json", ".jsonl", ".ndjson"}:
        return read_json_asset(path)
    if suffix in {".xls", ".xlsx"}:
        return read_excel_asset(path)
    if suffix == ".parquet":
        try:
            return pd.read_parquet(path), {}
        except Exception as exc:  # pragma: no cover - optional dependency path
            raise RuntimeError(
                "Unable to read Parquet. Install 'pyarrow' or 'fastparquet' to enable Parquet support."
            ) from exc
    raise ValueError(f"Unsupported file type: {suffix}")


def is_categorical_candidate(series: pd.Series) -> bool:
    non_null = series.dropna()
    if non_null.empty:
        return False
    if (
        ptypes.is_bool_dtype(series)
        or ptypes.is_object_dtype(series)
        or ptypes.is_string_dtype(series)
        or isinstance(series.dtype, pd.CategoricalDtype)
    ):
        return True
    if ptypes.is_datetime64_any_dtype(series):
        return False
    unique_count = int(non_null.nunique(dropna=True))
    return unique_count < len(non_null) and (
        unique_count <= 20 or (unique_count / len(non_null)) <= 0.05
    )


def extract_dataframe_metadata(dataframe: pd.DataFrame) -> dict[str, Any]:
    column_names = dataframe.columns.astype(str).tolist()
    data_types = {str(column): str(dtype) for column, dtype in dataframe.dtypes.items()}
    missing_value_counts = {str(column): int(value) for column, value in dataframe.isna().sum().items()}
    non_null_counts = {str(column): int(value) for column, value in dataframe.notna().sum().items()}
    categorical_distinct_counts = {
        str(column): int(dataframe[column].nunique(dropna=True))
        for column in dataframe.columns
        if is_categorical_candidate(dataframe[column])
    }
    return {
        "row_count": int(len(dataframe)),
        "column_count": int(len(column_names)),
        "column_names": column_names,
        "data_types": data_types,
        "missing_value_counts": missing_value_counts,
        "non_null_counts": non_null_counts,
        "categorical_distinct_counts": categorical_distinct_counts,
    }


def extract_asset_metadata(path: Path, input_dir: Path) -> dict[str, Any]:
    stat_result = path.stat()
    relative_path = path.relative_to(input_dir)
    dataframe, additional_metadata = read_tabular_asset(path)

    metadata = {
        "file_name": path.name,
        "file_stem": path.stem,
        "relative_path": str(relative_path).replace("\\", "/"),
        "file_extension": path.suffix.lower(),
        "file_type": path.suffix.lower().lstrip("."),
        "file_size_bytes": int(stat_result.st_size),
        "file_size_kb": round(stat_result.st_size / 1024, 2),
        "created_at": iso_timestamp(stat_result.st_ctime),
        "modified_at": iso_timestamp(stat_result.st_mtime),
    }
    metadata.update(extract_dataframe_metadata(dataframe))
    metadata.update(additional_metadata)
    return metadata


def flatten_record(record: dict[str, Any]) -> dict[str, Any]:
    flattened: dict[str, Any] = {}
    for key, value in record.items():
        if isinstance(value, (dict, list)):
            flattened[key] = json.dumps(value, sort_keys=True)
        else:
            flattened[key] = value
    return flattened


def write_catalog(records: list[dict[str, Any]], input_dir: Path, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    catalog_payload = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "input_directory": str(input_dir.resolve()),
        "asset_count": len(records),
        "assets": records,
    }

    if output_path.suffix.lower() == ".json":
        output_path.write_text(json.dumps(catalog_payload, indent=2), encoding="utf-8")
        return

    if output_path.suffix.lower() == ".csv":
        field_names: list[str] = sorted({key for record in records for key in record.keys()})
        with output_path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=field_names)
            writer.writeheader()
            for record in records:
                writer.writerow(flatten_record(record))
        return

    raise ValueError("Catalog output must end with .json or .csv")


def build_summary_report(records: list[dict[str, Any]]) -> str:
    if not records:
        return "No supported data assets were found.\n"

    file_type_counts = Counter(record["file_extension"] for record in records)
    file_sizes = [record["file_size_bytes"] for record in records]
    row_counts = [record["row_count"] for record in records]
    column_counts = [record["column_count"] for record in records]
    repeated_columns = Counter(
        column_name for record in records for column_name in record["column_names"]
    )
    largest_asset = max(records, key=lambda record: record["file_size_bytes"])
    widest_asset = max(records, key=lambda record: record["column_count"])
    tallest_asset = max(records, key=lambda record: record["row_count"])

    lines = [
        "Metadata Catalog Summary Report",
        f"Generated at: {datetime.now().isoformat(timespec='seconds')}",
        "",
        f"Assets processed: {len(records)}",
        f"File types observed: {', '.join(sorted(file_type_counts))}",
        f"Most common file type: {file_type_counts.most_common(1)[0][0]} ({file_type_counts.most_common(1)[0][1]} files)",
        f"Average file size: {mean(file_sizes):,.2f} bytes",
        f"Median file size: {median(file_sizes):,.2f} bytes",
        f"Average row count: {mean(row_counts):,.2f}",
        f"Average column count: {mean(column_counts):,.2f}",
        f"Total rows across assets: {sum(row_counts):,}",
        f"Largest file: {largest_asset['file_name']} ({largest_asset['file_size_bytes']:,} bytes)",
        f"Widest table: {widest_asset['file_name']} ({widest_asset['column_count']} columns)",
        f"Tallest table: {tallest_asset['file_name']} ({tallest_asset['row_count']:,} rows)",
        "",
        "File type distribution:",
    ]
    lines.extend(
        f"  - {file_type}: {count}"
        for file_type, count in sorted(file_type_counts.items(), key=lambda item: item[0])
    )
    lines.append("")
    lines.append("Most frequently observed columns:")
    lines.extend(
        f"  - {column_name}: {count} asset(s)"
        for column_name, count in repeated_columns.most_common(5)
    )
    lines.append("")
    lines.append("Per-asset overview:")
    lines.extend(
        f"  - {record['file_name']}: {record['row_count']} rows, {record['column_count']} columns, {record['file_size_bytes']:,} bytes"
        for record in sorted(records, key=lambda record: record["file_name"].lower())
    )
    lines.append("")
    return "\n".join(lines)


def find_supported_assets(input_dir: Path) -> list[Path]:
    return sorted(
        [
            path
            for path in input_dir.rglob("*")
            if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS
        ],
        key=lambda path: str(path).lower(),
    )


def main() -> int:
    args = build_parser().parse_args()
    input_dir = Path(args.input_dir).resolve()
    catalog_output = Path(args.catalog_output).resolve()
    summary_output = Path(args.summary_output).resolve()

    if not input_dir.exists() or not input_dir.is_dir():
        raise SystemExit(f"Input directory does not exist or is not a directory: {input_dir}")

    asset_paths = find_supported_assets(input_dir)
    if not asset_paths:
        raise SystemExit(
            f"No supported assets found in {input_dir}. Supported types: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
        )

    records = [extract_asset_metadata(path, input_dir) for path in asset_paths]
    write_catalog(records, input_dir, catalog_output)

    summary_output.parent.mkdir(parents=True, exist_ok=True)
    summary_output.write_text(build_summary_report(records), encoding="utf-8")

    print(f"Processed {len(records)} assets from {input_dir}")
    print(f"Catalog written to: {catalog_output}")
    print(f"Summary report written to: {summary_output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
