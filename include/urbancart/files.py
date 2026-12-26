"""T1-T2: find the POS files of a business day and decide whether enough stores have arrived."""
from __future__ import annotations

import datetime as dt
from pathlib import Path
import re
import csv


def list_sales_files(landing_dir, business_date: dt.date) -> dict[str, Path]:
    """T1. {store_id: path} of the files that count for this business day (DATASET.md §2)."""
    # step 1
    FILE_RE = re.compile(r"(S\d+)(?:_v(\d+))?\.csv", re.IGNORECASE)
    best = {}
    day_folder = Path(landing_dir) / "sales" / business_date.isoformat()

    # step 2
    if not day_folder.is_dir():
        return {}

    # step 3
    for f in day_folder.iterdir():
        m = FILE_RE.fullmatch(f.name)
        if m is None:
            continue
        if f.stat().st_size == 0:
            continue

        store = m.group(1).upper()
        version = int(m.group(2)) if m.group(2) else 1
        if store not in best or version > best[store][0]:
            best[store] = (version, f)
    return {store_id: store for store_id, (version, store) in best.items()}


def expected_stores(landing_dir, business_date: dt.date) -> list[str]:
    """T2. Sorted ids of the stores that are open on this business day (landing/stores.csv)."""
    result = []
    with open(Path(landing_dir)/ "stores.csv", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            opened = dt.date.fromisoformat(row["opened_on"])
            if opened > business_date:
                continue
            if row["closed_on"] and dt.date.fromisoformat(row["closed_on"]) <= business_date:
                continue
            result.append(row["store_id"])
        return sorted(result)


def sales_ready(landing_dir, business_date: dt.date, min_share: float) -> bool:
    """T2. True when files from at least `min_share` of the expected stores have arrived."""
    expected = expected_stores(landing_dir, business_date)
    found = list_sales_files(landing_dir, business_date)
    if not expected:
        return True

    arrived = 0
    for store in expected:
        if store in found:
            arrived += 1

    return arrived / len(expected) >= min_share
