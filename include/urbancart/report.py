"""T7: the daily report that operations reads every morning."""
from __future__ import annotations

import datetime as dt


def build_report(conn, business_date: dt.date, expected: list[str], files: dict) -> dict:
    """T7. The report dict of DATASET.md §5."""
    with conn.cursor() as curr:
        curr.execute("""
            SELECT store_id, rows_loaded, rows_rejected, duplicates
            FROM urbancart.load_audit
            WHERE business_date = %s
        """, (business_date,))
        rows = curr.fetchall()
        
        loaded_stores = [row[0] for row in rows]
        
        missing_stores = []
        for store in expected:
            if store not in loaded_stores:
                missing_stores.append(store)

        ignored_files = []
        for store_id, path in files.items():
            if store_id not in expected:
                ignored_files.append(path.name)

        rows_loaded = sum(row[1] for row in rows)
        rows_rejected = sum(row[2] for row in rows)
        duplicates    = sum(row[3] for row in rows)

        curr.execute("""
            SELECT reason, COUNT(*)
            FROM urbancart.rejects
            WHERE business_date = %s
            GROUP BY reason
            ORDER BY reason
        """, (business_date,))
        rejects_by_reason = dict(curr.fetchall())

        curr.execute("""
            SELECT COALESCE(SUM(net_amount),0)
            FROM urbancart.daily_store_sales
            WHERE business_date = %s
        """, (business_date,))
        net_amount = curr.fetchone()[0]

    return {
        "business_date": business_date.isoformat(),
        "expected_stores": sorted(expected),
        "loaded_stores": sorted(loaded_stores),
        "missing_stores": sorted(missing_stores),
        "ignored_files": sorted(ignored_files),
        "rows_loaded": rows_loaded,
        "rows_rejected": rows_rejected,
        "duplicates": duplicates,
        "rejects_by_reason": rejects_by_reason,
        "net_amount":  f"{net_amount:.2f}"
    }