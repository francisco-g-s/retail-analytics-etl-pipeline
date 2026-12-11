from pathlib import Path
import polars as pl
import psycopg


def start_etl_run(conn: psycopg.Connection) -> int:
    """Crea un registro en bi_sales.etl_runs con estado RUNNING y devuelve run_id."""
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO bi_sales.etl_runs (status, rows_processed)
            VALUES ('RUNNING', 0)
            RETURNING run_id;
            """
        )
        row = cur.fetchone()
    conn.commit()
    if row is None:
        raise RuntimeError("No se pudo obtener run_id al iniciar bi_sales.etl_runs.")
    return int(row[0])


def finish_etl_run(
    conn: psycopg.Connection,
    run_id: int,
    status: str,
    rows_processed: int,
    error_message: str | None = None,
) -> None:
    """Actualiza el registro de auditoría en bi_sales.etl_runs."""
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE bi_sales.etl_runs
            SET finished_at = NOW(),
                status = %s,
                rows_processed = %s,
                error_message = %s
            WHERE run_id = %s;
            """,
            (status, rows_processed, error_message, run_id),
        )
    conn.commit()


def upsert_products(conn: psycopg.Connection, products_df: pl.DataFrame) -> int:
    """Inserta o actualiza productos en bi_sales.dim_productos de forma idempotente."""
    rows = list(
        products_df.select(
            ["product_id", "product_name", "category", "unit_cost", "stock"]
        ).iter_rows()
    )
    if not rows:
        return 0

    query = """
        INSERT INTO bi_sales.dim_productos (
            product_id, product_name, category, unit_cost, stock, updated_at
        )
        VALUES (%s, %s, %s, %s, %s, NOW())
        ON CONFLICT (product_id) DO UPDATE SET
            product_name = EXCLUDED.product_name,
            category = EXCLUDED.category,
            unit_cost = EXCLUDED.unit_cost,
            stock = EXCLUDED.stock,
            updated_at = NOW();
    """
    with conn.cursor() as cur:
        cur.executemany(query, rows)
    conn.commit()
    return len(rows)


def upsert_sales(conn: psycopg.Connection, sales_df: pl.DataFrame) -> int:
    """Inserta o actualiza ventas en bi_sales.fact_ventas de forma idempotente."""
    rows = list(
        sales_df.select(
            [
                "order_id",
                "order_date",
                "product_id",
                "channel",
                "quantity",
                "unit_price",
                "discount_amount",
                "net_revenue",
                "gross_margin",
            ]
        ).iter_rows()
    )
    if not rows:
        return 0

    query = """
        INSERT INTO bi_sales.fact_ventas (
            order_id, order_date, product_id, channel, quantity,
            unit_price, discount_amount, net_revenue, gross_margin, updated_at
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
        ON CONFLICT (order_id) DO UPDATE SET
            order_date = EXCLUDED.order_date,
            product_id = EXCLUDED.product_id,
            channel = EXCLUDED.channel,
            quantity = EXCLUDED.quantity,
            unit_price = EXCLUDED.unit_price,
            discount_amount = EXCLUDED.discount_amount,
            net_revenue = EXCLUDED.net_revenue,
            gross_margin = EXCLUDED.gross_margin,
            updated_at = NOW();
    """
    with conn.cursor() as cur:
        cur.executemany(query, rows)
    conn.commit()
    return len(rows)


def load_parquet_to_postgres(database_url: str, processed_dir: Path) -> int:
    """Lee los Parquet transformados y los carga en Supabase registrando la ejecución."""
    products_path = processed_dir / "dim_productos.parquet"
    sales_path = processed_dir / "fact_ventas.parquet"

    if not products_path.exists() or not sales_path.exists():
        raise FileNotFoundError(
            f"Faltan archivos Parquet en {processed_dir}. Ejecuta primero la transformación."
        )

    products_df = pl.read_parquet(products_path)
    sales_df = pl.read_parquet(sales_path)

    with psycopg.connect(database_url) as conn:
        run_id = start_etl_run(conn)
        try:
            prod_count = upsert_products(conn, products_df)
            sales_count = upsert_sales(conn, sales_df)
            total_rows = prod_count + sales_count
            finish_etl_run(conn, run_id=run_id, status="SUCCESS", rows_processed=total_rows)
            return total_rows
        except Exception as exc:
            conn.rollback()
            finish_etl_run(
                conn,
                run_id=run_id,
                status="FAILED",
                rows_processed=0,
                error_message=str(exc)[:1000],
            )
            raise