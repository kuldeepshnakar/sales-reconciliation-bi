"""Seed SQLite database with B2B retail orders, invoices, and discrepancies."""

from datetime import date, timedelta
from pathlib import Path
import random
import sqlite3

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "reconciliation.db"
RANDOM_SEED = 20260401

TOTAL_ORDERS = 12000
MISSING_INVOICE_COUNT = 200
PRICE_VARIANCE_COUNT = 95
DUPLICATE_ORDER_COUNT = 20  # 20 orders billed twice = 40 duplicate invoice records

REGIONS = ("North America", "EMEA", "APAC", "LATAM")
CATEGORIES = (
    "Electronics",
    "Apparel",
    "Home & Office",
    "Industrial Supply",
    "Packaging",
)
COMPANY_PREFIXES = (
    "Summit",
    "Beacon",
    "Harbor",
    "Crestline",
    "Northstar",
    "Keystone",
    "Meridian",
    "Redwood",
    "Ironwood",
    "Clearwater",
    "Bridgeport",
    "Oakridge",
    "Silverline",
    "Westfield",
    "Vanguard",
    "Bluewater",
)
COMPANY_SUFFIXES = (
    "Supply Co.",
    "Distributors",
    "Wholesale",
    "Trading Group",
    "Merchants",
    "Partners LLC",
    "Enterprises",
    "Goods Inc.",
)


def build_customers(rng: random.Random, count: int = 250) -> list[tuple[str, str, str]]:
    """Generate a deterministic catalog of B2B retail customers."""
    customers = []
    for idx in range(1, count + 1):
        customer_id = f"CUST-{1000 + idx}"
        name = f"{rng.choice(COMPANY_PREFIXES)} {rng.choice(COMPANY_SUFFIXES)}"
        region = rng.choice(REGIONS)
        customers.append((customer_id, name, region))
    return customers


def build_products(rng: random.Random, count: int = 40) -> list[tuple[str, str, float]]:
    """Generate a deterministic catalog of SKUs, categories, and base prices."""
    products = []
    for idx in range(1, count + 1):
        sku = f"SKU-{100 + idx}"
        category = CATEGORIES[(idx - 1) % len(CATEGORIES)]
        base_price = round(rng.uniform(15.0, 420.0), 2)
        products.append((sku, category, base_price))
    return products


def fiscal_quarter_for(order_date: date) -> str:
    """Return YYYY-QN label for a 2026 calendar date."""
    quarter = ((order_date.month - 1) // 3) + 1
    return f"{order_date.year}-Q{quarter}"


def create_schema(conn: sqlite3.Connection) -> None:
    """Create system_orders and actual_invoices tables from scratch."""
    conn.executescript(
        """
        DROP TABLE IF EXISTS actual_invoices;
        DROP TABLE IF EXISTS system_orders;

        CREATE TABLE system_orders (
            order_id TEXT PRIMARY KEY,
            customer_id TEXT NOT NULL,
            customer_name TEXT NOT NULL,
            region TEXT NOT NULL,
            product_sku TEXT NOT NULL,
            product_category TEXT NOT NULL,
            order_date TEXT NOT NULL,
            fiscal_quarter TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            unit_price REAL NOT NULL,
            order_total REAL NOT NULL,
            currency TEXT NOT NULL,
            order_status TEXT NOT NULL
        );

        CREATE TABLE actual_invoices (
            invoice_id TEXT PRIMARY KEY,
            order_id TEXT NOT NULL,
            customer_id TEXT NOT NULL,
            invoice_date TEXT NOT NULL,
            invoiced_quantity INTEGER NOT NULL,
            invoiced_unit_price REAL NOT NULL,
            invoiced_total REAL NOT NULL,
            billing_status TEXT NOT NULL
        );

        CREATE INDEX idx_invoices_order_id ON actual_invoices(order_id);
        CREATE INDEX idx_orders_quarter ON system_orders(fiscal_quarter);
        """
    )


def generate_orders(rng: random.Random) -> list[tuple]:
    """Generate 12,000 B2B retail orders spanning Q1-Q4 2026."""
    customers = build_customers(rng)
    products = build_products(rng)
    start_date = date(2026, 1, 1)
    total_days = 365
    statuses = ("Fulfilled", "Shipped")

    orders = []
    for i in range(1, TOTAL_ORDERS + 1):
        order_id = f"ORD-2026-{i:05d}"
        customer_id, customer_name, region = rng.choice(customers)
        sku, category, base_price = rng.choice(products)
        order_dt = start_date + timedelta(days=rng.randrange(total_days))
        quarter = fiscal_quarter_for(order_dt)
        quantity = rng.randint(5, 220)
        # Slight contract-tier jitter around base catalog price
        unit_price = round(base_price * rng.uniform(0.95, 1.05), 2)
        order_total = round(quantity * unit_price, 2)
        status = rng.choice(statuses)
        orders.append(
            (
                order_id,
                customer_id,
                customer_name,
                region,
                sku,
                category,
                order_dt.isoformat(),
                quarter,
                quantity,
                unit_price,
                order_total,
                "USD",
                status,
            )
        )
    return orders


def generate_invoices(rng: random.Random, orders: list[tuple]) -> list[tuple]:
    """Generate 11,820 invoices with missing, price-variance, and duplicate anomalies."""
    indices = list(range(len(orders)))
    rng.shuffle(indices)

    missing_set = set(indices[:MISSING_INVOICE_COUNT])
    variance_set = set(
        indices[MISSING_INVOICE_COUNT : MISSING_INVOICE_COUNT + PRICE_VARIANCE_COUNT]
    )
    duplicate_set = set(
        indices[
            MISSING_INVOICE_COUNT
            + PRICE_VARIANCE_COUNT : MISSING_INVOICE_COUNT
            + PRICE_VARIANCE_COUNT
            + DUPLICATE_ORDER_COUNT
        ]
    )

    year_end = date(2026, 12, 31)
    billing_statuses = ("Posted", "Paid", "Pending")
    invoices = []
    inv_seq = 1

    for idx, order in enumerate(orders):
        if idx in missing_set:
            continue

        order_id = order[0]
        customer_id = order[1]
        order_dt = date.fromisoformat(order[6])
        quantity = order[8]
        unit_price = order[9]

        inv_dt = min(order_dt + timedelta(days=rng.randint(1, 5)), year_end)

        if idx in variance_set:
            pct_shift = rng.uniform(0.02, 0.08)
            direction = rng.choice((-1.0, 1.0))
            invoiced_unit_price = round(unit_price * (1.0 + direction * pct_shift), 2)
            # Ensure rounding does not collapse the variance to zero
            if abs(invoiced_unit_price - unit_price) < 0.01:
                invoiced_unit_price = round(unit_price * (1.0 + 0.03 * direction), 2)
        else:
            invoiced_unit_price = unit_price

        invoiced_total = round(quantity * invoiced_unit_price, 2)
        status = rng.choice(billing_statuses)

        invoices.append(
            (
                f"INV-2026-{inv_seq:05d}",
                order_id,
                customer_id,
                inv_dt.isoformat(),
                quantity,
                invoiced_unit_price,
                invoiced_total,
                status,
            )
        )
        inv_seq += 1

        if idx in duplicate_set:
            dup_dt = min(inv_dt + timedelta(days=rng.randint(1, 3)), year_end)
            invoices.append(
                (
                    f"INV-2026-{inv_seq:05d}",
                    order_id,
                    customer_id,
                    dup_dt.isoformat(),
                    quantity,
                    invoiced_unit_price,
                    invoiced_total,
                    "Posted",
                )
            )
            inv_seq += 1

    return invoices


def seed_database(db_path: Path = DB_PATH) -> None:
    """Create and populate the SQLite reconciliation database."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    rng = random.Random(RANDOM_SEED)

    orders = generate_orders(rng)
    invoices = generate_invoices(rng, orders)

    with sqlite3.connect(db_path) as conn:
        create_schema(conn)
        conn.executemany(
            """
            INSERT INTO system_orders (
                order_id, customer_id, customer_name, region,
                product_sku, product_category, order_date, fiscal_quarter,
                quantity, unit_price, order_total, currency, order_status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            orders,
        )
        conn.executemany(
            """
            INSERT INTO actual_invoices (
                invoice_id, order_id, customer_id, invoice_date,
                invoiced_quantity, invoiced_unit_price, invoiced_total, billing_status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            invoices,
        )
        conn.commit()

    print(
        f"Seeded {db_path}: {len(orders)} system_orders, "
        f"{len(invoices)} actual_invoices."
    )


if __name__ == "__main__":
    seed_database()
