from pathlib import Path
import polars as pl


def transform_products(raw_products: list[dict], processed_dir: Path) -> pl.DataFrame:
    """Limpia y tipifica el catálogo de productos y lo guarda en Parquet."""
    df = (
        pl.DataFrame(raw_products)
        .select(
            [
                pl.col("id").cast(pl.Utf8).str.strip_chars().alias("product_id"),
                pl.col("title").cast(pl.Utf8).str.strip_chars().alias("product_name"),
                pl.col("category").cast(pl.Utf8).str.strip_chars().alias("category"),
                pl.col("price").cast(pl.Float64).alias("list_price"),
                pl.col("stock").cast(pl.Int64).fill_null(0).alias("stock"),
            ]
        )
        .filter(
            pl.col("product_id").is_not_null() & (pl.col("product_id") != "")
            & pl.col("product_name").is_not_null() & (pl.col("product_name") != "")
            & pl.col("category").is_not_null() & (pl.col("category") != "")
            & pl.col("list_price").is_not_null() & (pl.col("list_price") > 0)
            & (pl.col("stock") >= 0)
        )
        .unique(subset=["product_id"], keep="last")
        .with_columns(
            (pl.col("list_price") * 0.62).round(2).alias("unit_cost")
        )
        .select(["product_id", "product_name", "category", "unit_cost", "stock"])
    )

    if df.is_empty():
        raise ValueError("No quedaron productos válidos tras la transformación con Polars.")

    df.write_parquet(processed_dir / "dim_productos.parquet")
    return df


def transform_sales(
    raw_sales: list[dict],
    products_df: pl.DataFrame,
    processed_dir: Path,
) -> pl.DataFrame:
    """Valida ventas, calcula ingresos netos y margen bruto, y guarda en Parquet."""
    valid_ids = products_df.select("product_id")

    df = (
        pl.DataFrame(raw_sales)
        .select(
            [
                pl.col("order_id").cast(pl.Utf8).str.strip_chars().alias("order_id"),
                pl.col("order_date").cast(pl.Utf8).str.to_date("%Y-%m-%d", strict=False).alias("order_date"),
                pl.col("product_id").cast(pl.Utf8).str.strip_chars().alias("product_id"),
                pl.col("channel").cast(pl.Utf8).str.strip_chars().alias("channel"),
                pl.col("quantity").cast(pl.Int64).alias("quantity"),
                pl.col("unit_price").cast(pl.Float64).alias("unit_price"),
                pl.col("discount_amount").cast(pl.Float64).fill_null(0.0).alias("discount_amount"),
            ]
        )
        .join(valid_ids, on="product_id", how="inner")
        .join(
            products_df.select(["product_id", "unit_cost"]),
            on="product_id",
            how="left",
        )
        .filter(
            pl.col("order_id").is_not_null() & (pl.col("order_id") != "")
            & pl.col("order_date").is_not_null()
            & pl.col("channel").is_not_null() & (pl.col("channel") != "")
            & pl.col("quantity").is_not_null() & (pl.col("quantity") > 0)
            & pl.col("unit_price").is_not_null() & (pl.col("unit_price") >= 0)
            & (pl.col("discount_amount") >= 0)
        )
        .unique(subset=["order_id"], keep="last")
        .with_columns(
            pl.max_horizontal(
                pl.lit(0.0),
                (pl.col("unit_price") * pl.col("quantity").cast(pl.Float64))
                - pl.col("discount_amount"),
            )
            .round(2)
            .alias("net_revenue")
        )
        .with_columns(
            (
                pl.col("net_revenue")
                - (pl.col("unit_cost") * pl.col("quantity").cast(pl.Float64))
            )
            .round(2)
            .alias("gross_margin")
        )
        .select(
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
        )
    )

    df.write_parquet(processed_dir / "fact_ventas.parquet")
    return df