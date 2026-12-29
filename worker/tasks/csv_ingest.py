"""csv-ingest: ETL pipeline. Picks up CSV files dropped in /data/inbox (from the
dashboard upload or the seed job), validates every row, loads valid rows into
PostgreSQL and moves the file to processed/ or rejected/ with an error report."""
import csv
import datetime as dt
import json
import shutil
from decimal import Decimal, InvalidOperation

from .common import INBOX_DIR, db, stamp

REQUIRED = ["date", "category", "item", "quantity", "unit_price"]


def _validate(row):
    errors = []
    try:
        d = dt.date.fromisoformat((row.get("date") or "").strip())
    except ValueError:
        d, errors = None, errors + ["invalid date (use YYYY-MM-DD)"]
    try:
        q = int(row.get("quantity", ""))
        if q <= 0:
            errors.append("quantity must be > 0")
    except ValueError:
        q, errors = None, errors + ["quantity is not a number"]
    try:
        p = Decimal(row.get("unit_price", ""))
        if p < 0:
            errors.append("unit_price must be >= 0")
    except InvalidOperation:
        p, errors = None, errors + ["unit_price is not a number"]
    for f in ("category", "item"):
        if not (row.get(f) or "").strip():
            errors.append(f"{f} is empty")
    return (d, row.get("category", "").strip(), row.get("item", "").strip(), q, p), errors


def run(ctx):
    max_bad_pct = ctx.env_float("MAX_BAD_ROWS_PCT", 20.0)
    files = sorted(INBOX_DIR.glob("*.csv"))
    if not files:
        ctx.log("inbox empty, nothing to do")
        return {"files": 0, "loaded": 0, "rejected_rows": 0}

    loaded = bad = 0
    results = []
    for f in files:
        good, errors = [], []
        with open(f, newline="", encoding="utf-8-sig") as fh:
            reader = csv.DictReader(fh)
            missing = [c for c in REQUIRED if c not in (reader.fieldnames or [])]
            if missing:
                errors.append({"line": 1, "errors": [f"missing columns: {', '.join(missing)}"]})
            else:
                for i, row in enumerate(reader, start=2):
                    values, errs = _validate(row)
                    if errs:
                        errors.append({"line": i, "errors": errs})
                    else:
                        good.append(values)

        total = len(good) + len(errors)
        bad_pct = 100 * len(errors) / total if total else 100
        if missing or bad_pct > max_bad_pct:
            dest = INBOX_DIR / "rejected" / f"{stamp()}-{f.name}"
            shutil.move(f, dest)
            dest.with_suffix(".errors.json").write_text(json.dumps(errors[:200], indent=2))
            ctx.log("file rejected", file=f.name, bad_rows=len(errors), bad_pct=round(bad_pct, 1), level="WARN")
            results.append({"file": f.name, "status": "rejected", "bad_rows": len(errors)})
            bad += len(errors)
            continue

        with db() as conn:
            with conn.cursor() as cur:
                cur.executemany(
                    """INSERT INTO sales_records (source_file, sale_date, category, item, quantity, unit_price)
                       VALUES (%s, %s, %s, %s, %s, %s)""", [(f.name, *v) for v in good])
        dest = INBOX_DIR / "processed" / f"{stamp()}-{f.name}"
        shutil.move(f, dest)
        if errors:
            dest.with_suffix(".errors.json").write_text(json.dumps(errors, indent=2))
        loaded += len(good)
        bad += len(errors)
        ctx.log("file loaded", file=f.name, rows=len(good), skipped=len(errors))
        results.append({"file": f.name, "status": "loaded", "rows": len(good), "skipped": len(errors)})

    return {"files": len(files), "loaded": loaded, "rejected_rows": bad, "details": results}
