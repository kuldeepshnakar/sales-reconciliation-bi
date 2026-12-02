# Sales & Invoice Reconciliation BI

SQLite, SQL, and Power BI reconciliation pipeline for Q1-Q4 2026 B2B retail orders and invoices.

## Repository Structure

```text
.
|-- .gitignore
|-- README.md
|-- dax/
|   `-- recon_measures.dax
|-- sql/
|   `-- reconciliation_views.sql
`-- src/
    |-- seed_database.py
    `-- export_for_bi.py
```

Running the scripts creates `data/reconciliation.db` and `data/bi_exports/*.csv`.

## Database Schema

`data/reconciliation.db` contains two base tables:

### `system_orders` (12,000 rows)
- `order_id` (`TEXT`, Primary Key): Unique order identifier (`ORD-2026-00001` to `ORD-2026-12000`)
- `customer_id` (`TEXT`): B2B customer account ID (`CUST-1001` to `CUST-1250`)
- `customer_name` (`TEXT`): Customer account name
- `region` (`TEXT`): `North America`, `EMEA`, `APAC`, or `LATAM`
- `product_sku` (`TEXT`): Product SKU (`SKU-101` to `SKU-140`)
- `product_category` (`TEXT`): `Electronics`, `Apparel`, `Home & Office`, `Industrial Supply`, or `Packaging`
- `order_date` (`TEXT`): ISO date (`2026-01-01` to `2026-12-31`)
- `fiscal_quarter` (`TEXT`): `2026-Q1` through `2026-Q4`
- `quantity` (`INTEGER`): Ordered unit count (5 to 220)
- `unit_price` (`REAL`): Contract unit price in USD
- `order_total` (`REAL`): `ROUND(quantity * unit_price, 2)`
- `currency` (`TEXT`): `USD`
- `order_status` (`TEXT`): `Fulfilled` or `Shipped`

### `actual_invoices` (11,820 rows)
- `invoice_id` (`TEXT`, Primary Key): Unique invoice identifier (`INV-2026-00001` to `INV-2026-11820`)
- `order_id` (`TEXT`, Indexed): Referenced order ID (non-unique to allow duplicate billing records)
- `customer_id` (`TEXT`): B2B customer account ID
- `invoice_date` (`TEXT`): ISO date within 2026 (1 to 5 days after `order_date`)
- `invoiced_quantity` (`INTEGER`): Billed unit count
- `invoiced_unit_price` (`REAL`): Billed unit price in USD
- `invoiced_total` (`REAL`): `ROUND(invoiced_quantity * invoiced_unit_price, 2)`
- `billing_status` (`TEXT`): `Posted`, `Paid`, or `Pending`

## Discrepancy Rules

`src/seed_database.py` uses a fixed random seed (`20260401`) to inject three disjoint accounting anomalies across the 12,000 orders:

1. **Missing Invoices (200 orders):** Orders present in `system_orders` with no matching `order_id` in `actual_invoices` (11,800 unique orders invoiced).
2. **Unit Price Variances (95 matched records):** Matched order-invoice pairs where `invoiced_unit_price` shifts by 2% to 8% above or below `unit_price`.
3. **Duplicate Invoices (20 orders / 40 invoice records):** Twenty orders billed twice under separate `invoice_id` values sharing the same `order_id`, adding 20 excess rows (`11,800 + 20 = 11,820` total rows in `actual_invoices`).

## SQL Reconciliation Views

`sql/reconciliation_views.sql` defines three views over the base tables:

- **`vw_missing_invoices`**: `LEFT JOIN` from `system_orders` to `actual_invoices` filtering `WHERE i.invoice_id IS NULL`. Surfaces unbilled revenue by order, customer, region, and quarter.
- **`vw_price_variances`**: `INNER JOIN` matching orders and invoices where `ABS(i.invoiced_unit_price - o.unit_price) > 0.001`. Computes `unit_price_variance`, `variance_pct`, `financial_variance` (`invoiced_total - order_total`), `abs_financial_variance`, and `variance_direction` (`Overbilled` or `Underbilled`).
- **`vw_duplicate_invoices`**: Windowed partition over `order_id` (`ROW_NUMBER()` and `COUNT(*)`) returning every invoice record whose `order_id` appears more than once, along with `excess_exposure_amount` for sequence numbers greater than 1.

## Quickstart

Run both Python scripts from the repository root (Python 3.10+, standard library only):

```bash
python src/seed_database.py
python src/export_for_bi.py
```

This builds `data/reconciliation.db`, applies `sql/reconciliation_views.sql`, and writes five CSV files to `data/bi_exports/`:

- `system_orders.csv`
- `actual_invoices.csv`
- `vw_missing_invoices.csv`
- `vw_price_variances.csv`
- `vw_duplicate_invoices.csv`

## Connecting Power BI

Because `src/export_for_bi.py` writes flat CSVs, Power BI Desktop can load all tables and reconciliation views directly without an ODBC SQLite driver:

1. Open Power BI Desktop and select **Get data > Text/CSV**.
2. Load all five files from `data/bi_exports/` (`system_orders`, `actual_invoices`, `vw_missing_invoices`, `vw_price_variances`, and `vw_duplicate_invoices`).
3. Verify data types in Power Query (dates as `Date`, totals/prices as `Fixed decimal number` or `Decimal number`, quantities as `Whole number`).
4. In **Model view**, create one-to-many relationships from `system_orders[order_id]` (`1`) to each of the other four tables on `order_id` (`*`) with single-direction cross-filtering.
5. Create a dedicated `_Measures` table (or attach to `system_orders`) and paste the six DAX measures from `dax/recon_measures.dax`:
   - `Total Ordered Value`
   - `Total Invoiced Value`
   - `Net Variance Amount`
   - `Unbilled Order Count`
   - `Duplicate Invoice Exposure`
   - `Reconciliation Accuracy %`
