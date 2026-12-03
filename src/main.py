import logging
from src.config import get_settings
from src.extract import fetch_products, simulate_sales
from src.load import load_parquet_to_postgres
from src.transform import transform_products, transform_sales

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger(__name__)


def run_pipeline(sales_seed: int | None = 42) -> None:
    settings = get_settings()
    logger.info("Iniciando pipeline ETL de ventas...")

    raw_products = fetch_products(settings.api_products_url, settings.raw_data_dir)
    logger.info("Extraídos %s productos crudos.", len(raw_products))

    raw_sales = simulate_sales(raw_products, seed=sales_seed)
    logger.info("Simuladas %s transacciones de venta.", len(raw_sales))

    products_df = transform_products(raw_products, settings.processed_data_dir)
    sales_df = transform_sales(raw_sales, products_df, settings.processed_data_dir)
    logger.info(
        "Transformación completada con Polars: %s productos, %s ventas.",
        products_df.height,
        sales_df.height,
    )

    total_loaded = load_parquet_to_postgres(
        database_url=settings.database_url,
        processed_dir=settings.processed_data_dir,
    )
    logger.info("Carga en Supabase finalizada. Total de filas procesadas: %s", total_loaded)


if __name__ == "__main__":
    run_pipeline()
