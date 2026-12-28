"""T4: read one POS file into valid rows and rejects."""
from __future__ import annotations

import csv
import datetime as dt
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from . import parsing


@dataclass
class Batch:
    """The result of reading one POS file (given: don't change it)."""
    file_name: str
    rows: list[dict] = field(default_factory=list)       # valid, de-duplicated lines
    rejects: list[tuple[int, str]] = field(default_factory=list)   # (line_number, reason)
    rows_read: int = 0
    duplicates: int = 0


def load_catalog(landing_dir) -> dict[str, str]:
    """sku -> unit ('pcs' or 'kg'). Given."""
    with open(Path(landing_dir) / "catalog" / "products.csv", newline="", encoding="utf-8") as f:
        return {r["sku"].strip().upper(): r["unit"].strip() for r in csv.DictReader(f)}


def read_sales_file(path, business_date: dt.date, catalog: dict[str, str]) -> Batch:
    """T4. Read one POS file: valid de-duplicated rows, rejects with line numbers (DATASET.md §2)."""
    batch = Batch(file_name=Path(path).name)
    with open(path, newline="", encoding="utf-8") as f:
        header = f.readline()
        delimiter = ";" if ";" in header else ","
        f.seek(0)
        reader = csv.DictReader(f, delimiter=delimiter)
        seen = set()
        for line_number, row in enumerate(reader, start=2):
            """ receipt_id, line_no, sold_at, sku, qty, unit_price, discount, amount, payment (types: str, int, datetime, str, Decimal, Decimal, Decimal, Decimal, str) """
            # check sold_at
            batch.rows_read += 1
            try:
                sold_at = parsing.parse_sold_at(row["sold_at"])
            except ValueError:
                batch.rejects.append((line_number, "BAD_TIMESTAMP"))
                continue

            # check business_date_of
            if parsing.business_date_of(sold_at) != business_date:
                batch.rejects.append((line_number, "WRONG_DATE"))
                continue

            # check sku
            sku = row["sku"].replace(" ", "").upper()
            if sku not in catalog:
                batch.rejects.append((line_number, "UNKNOWN_SKU"))
                continue
            unit = catalog[sku]

            # check qty
            try:
                qty = parsing.parse_qty(row["qty"], unit)
            except ValueError:
                batch.rejects.append((line_number, "BAD_QTY"))
                continue

            # check unit_price
            try:
                unit_price = parsing.parse_price(row["unit_price"])
            except ValueError:
                batch.rejects.append((line_number, "BAD_PRICE"))
                continue

            # check discount
            try:
                discount = parsing.parse_discount(row["discount"])
            except ValueError:
                batch.rejects.append((line_number, "BAD_DISCOUNT"))
                continue

            key = (row["receipt_id"], row["line_no"])
            if key in seen:
                batch.duplicates += 1
                continue
            else:
                seen.add(key)

            amount =(qty * unit_price * (1 - discount)).quantize(Decimal("0.01"), ROUND_HALF_UP)
            line_no = int(row["line_no"])

            batch.rows.append({
                "receipt_id": row["receipt_id"],
                "line_no": line_no,
                "sold_at": sold_at,
                "sku":sku,
                "qty":qty,
                "unit_price": unit_price,
                "discount":discount,
                "amount":amount,
                "payment": row["payment"]
            })


    return batch


