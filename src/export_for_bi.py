"""Execute reconciliation SQL views and export tables/views as CSVs for Power BI."""

import csv
from pathlib import Path
import sqlite3

ROOT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = ROOT_DIR / "data" / "reconciliation.db"
SQL_PATH = ROOT_DIR / "sql" / "reconciliation_views.sql"
EXPORT_DIR = ROOT_DIR / "data" / "bi_exports"

EXPORT_TARGETS = (
    "system_orders",
    "actual_invoices",
    "vw_missing_invoices",
    "vw_price_variances",
    "vw_duplicate_invoices",
)


def apply_views(conn: sqlite3.Connection, sql_path: Path) -> None:
    """Run the reconciliation view definitions against SQLite."""
    sql_script = sql_path.read_text(encoding="utf-8")
    conn.executescript(sql_script)


def export_relation_to_csv(
    conn: sqlite3.Connection, relation_name: str, output_dir: Path
) -> int:
    """Write all rows of a SQLite table or view to a UTF-8 CSV file."""
    cursor = conn.execute(f"SELECT * FROM {relation_name}")
    headers = [desc[0] for desc in cursor.description]
    rows = cursor.fetchall()

    out_path = output_dir / f"{relation_name}.csv"
    with out_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(headers)
        writer.writerows(rows)

    return len(rows)


def export_all(
    db_path: Path = DB_PATH,
    sql_path: Path = SQL_PATH,
    export_dir: Path = EXPORT_DIR,
) -> dict[str, int]:
    """Create views and export tables and views to CSV."""
    if not db_path.exists():
        raise FileNotFoundError(
            f"Database not found at {db_path}. Run src/seed_database.py first."
        )

    export_dir.mkdir(parents=True, exist_ok=True)
    counts: dict[str, int] = {}

    with sqlite3.connect(db_path) as conn:
        apply_views(conn, sql_path)
        for target in EXPORT_TARGETS:
            counts[target] = export_relation_to_csv(conn, target, export_dir)

    return counts


def main() -> None:
    counts = export_all()
    print(f"Exported BI datasets to {EXPORT_DIR}:")
    for name, row_count in counts.items():
        print(f"  - {name}.csv: {row_count} rows")


if __name__ == "__main__":
    main()
