"""Complaint intake.

Reads a daily NCRP-style export in XLSX or CSV and maps the columns the Cyber
Wing actually uses onto the fields PatrolLens works with. Export layouts differ
between offices and between weeks, so the mapping is by header alias rather
than by column position, and the header row itself is detected rather than
assumed to be row 1.
"""
from __future__ import annotations

import csv
import io
from pathlib import Path
from typing import Dict, List, Optional, Tuple

ALIASES: Dict[str, List[str]] = {
    "complaint_id": [
        "complaint id", "complaintid", "complaint no", "complaint number",
        "acknowledgement no", "acknowledgement number", "ack no", "acknowledgment no",
        "case no", "case number", "fir no", "crime no", "crime number", "id",
    ],
    "received_date": [
        "date of complaint", "complaint date", "date", "received date",
        "date of receipt", "complaint received date",
    ],
    "category": [
        "category", "crime category", "sub category", "subcategory",
        "complaint category", "type of crime", "fraud category",
    ],
    "additional_info": [
        "crime additional information", "additional information",
        "additional info", "complaint description", "brief facts",
        "description", "remarks", "details", "narrative", "complaint details",
    ],
    "suspect_name": ["suspect name", "suspect", "accused name", "name of suspect", "accused"],
    "suspect_phone": ["suspect mobile", "suspect phone", "suspect contact", "mobile no", "mobile number"],
    "suspect_account": ["suspect account", "suspect account no", "bank account", "account no", "upi id", "suspect upi"],
    "district": ["district", "district name"],
    "station": ["police station", "station", "ps"],
}

REQUIRED = ("complaint_id", "additional_info")


def _normalise_header(value: str) -> str:
    return " ".join(str(value or "").strip().lower().replace("_", " ").replace(".", " ").split())


def map_headers(headers: List[str]) -> Dict[str, int]:
    mapping: Dict[str, int] = {}
    normalised = [_normalise_header(h) for h in headers]
    for field, aliases in ALIASES.items():
        for alias in aliases:
            if alias in normalised:
                mapping[field] = normalised.index(alias)
                break
    return mapping


def _row_dict(row: List[str], mapping: Dict[str, int], headers: List[str]) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for field, index in mapping.items():
        value = row[index] if index < len(row) else ""
        out[field] = str(value or "").strip()
    out["_raw"] = {headers[i]: (row[i] if i < len(row) else "") for i in range(len(headers))}
    return out


def _find_header(rows: List[List[str]]) -> Tuple[int, Dict[str, int]]:
    best = (-1, {})
    for index, row in enumerate(rows[:15]):
        mapping = map_headers(row)
        score = len(mapping)
        if score > len(best[1]):
            best = (index, mapping)
    return best


def parse_csv(data: bytes) -> List[Dict[str, str]]:
    text = data.decode("utf-8-sig", errors="replace")
    sample = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    rows = list(csv.reader(io.StringIO(text), dialect))
    return _rows_from_grid(rows)


def parse_xlsx(path_or_bytes) -> List[Dict[str, str]]:
    from openpyxl import load_workbook

    if isinstance(path_or_bytes, (bytes, bytearray)):
        handle = io.BytesIO(path_or_bytes)
    else:
        handle = path_or_bytes
    workbook = load_workbook(handle, read_only=True, data_only=True)
    sheet = workbook[workbook.sheetnames[0]]
    grid: List[List[str]] = []
    for row in sheet.iter_rows(values_only=True):
        grid.append(["" if cell is None else str(cell) for cell in row])
    workbook.close()
    return _rows_from_grid(grid)


def _rows_from_grid(grid: List[List[str]]) -> List[Dict[str, str]]:
    if not grid:
        raise ValueError("The file is empty.")
    header_index, mapping = _find_header(grid)
    missing = [field for field in REQUIRED if field not in mapping]
    if missing:
        found = ", ".join(h for h in grid[header_index] if str(h).strip())[:300]
        raise ValueError(
            "Could not find the required column(s): "
            + ", ".join(missing)
            + ". Headers found in the file: " + (found or "(none)")
        )
    headers = [str(h).strip() for h in grid[header_index]]
    records: List[Dict[str, str]] = []
    for offset, row in enumerate(grid[header_index + 1:], start=header_index + 2):
        if not any(str(cell).strip() for cell in row):
            continue
        record = _row_dict(row, mapping, headers)
        record["_row"] = str(offset)
        if not record.get("complaint_id"):
            record["complaint_id"] = "ROW-" + str(offset)
        records.append(record)
    return records


def parse_file(path: Path) -> List[Dict[str, str]]:
    suffix = path.suffix.lower()
    if suffix in (".xlsx", ".xlsm"):
        return parse_xlsx(path)
    if suffix == ".xls":
        raise ValueError("Legacy .xls files are not supported. Save the export as .xlsx or .csv.")
    return parse_csv(path.read_bytes())


def parse_upload(filename: str, data: bytes) -> List[Dict[str, str]]:
    suffix = Path(filename).suffix.lower()
    if suffix in (".xlsx", ".xlsm"):
        return parse_xlsx(data)
    if suffix == ".xls":
        raise ValueError("Legacy .xls files are not supported. Save the export as .xlsx or .csv.")
    if suffix in (".csv", ".txt"):
        return parse_csv(data)
    raise ValueError("Unsupported file type. Upload an .xlsx or .csv export.")
