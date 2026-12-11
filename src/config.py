from dataclasses import dataclass
from pathlib import Path
import os
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    database_url: str
    api_products_url: str
    raw_data_dir: Path
    processed_data_dir: Path


def get_settings() -> Settings:
    database_url = os.getenv("DATABASE_URL", "").strip()
    if not database_url:
        raise ValueError(
            "Falta la variable de entorno DATABASE_URL. "
            "Configúrala en tu archivo .env o en las variables del entorno."
        )

    api_products_url = os.getenv(
        "API_PRODUCTS_URL", "https://dummyjson.com/products?limit=100"
    ).strip()

    raw_dir = BASE_DIR / os.getenv("RAW_DATA_DIR", "data/raw").strip()
    processed_dir = BASE_DIR / os.getenv("PROCESSED_DATA_DIR", "data/processed").strip()

    raw_dir.mkdir(parents=True, exist_ok=True)
    processed_dir.mkdir(parents=True, exist_ok=True)

    return Settings(
        database_url=database_url,
        api_products_url=api_products_url,
        raw_data_dir=raw_dir,
        processed_data_dir=processed_dir,
    )