from datetime import date, timedelta
import json
from pathlib import Path
import random
import httpx


def fetch_products(api_url: str, raw_dir: Path, timeout: float = 15.0) -> list[dict]:
    """Descarga productos desde la API pública y guarda el JSON crudo en data/raw/."""
    with httpx.Client(timeout=timeout) as client:
        response = client.get(api_url)
        response.raise_for_status()
        payload = response.json()

    products = payload.get("products", [])
    if not isinstance(products, list) or not products:
        raise ValueError("La respuesta de la API no contiene una lista válida de productos.")

    raw_file = raw_dir / "products_raw.json"
    raw_file.write_text(json.dumps(products, indent=2, ensure_ascii=False), encoding="utf-8")
    return products


def simulate_sales(
    products: list[dict],
    days: int = 14,
    orders_per_day: int = 25,
    seed: int | None = 42,
) -> list[dict]:
    """Simula pedidos diarios multicanal a partir de los productos extraídos."""
    rng = random.Random(seed)
    channels = ["Web", "Mobile App", "Marketplace"]
    today = date.today()
    records: list[dict] = []

    for day_offset in range(days):
        order_date = today - timedelta(days=(days - 1 - day_offset))
        for order_idx in range(orders_per_day):
            product = rng.choice(products)
            unit_price = float(product.get("price", 0.0))
            quantity = rng.randint(1, 4)
            discount_rate = rng.choice([0.0, 0.0, 0.05, 0.10, 0.15])
            gross_amount = round(unit_price * quantity, 2)
            discount_amount = round(gross_amount * discount_rate, 2)

            order_id = f"ORD-{order_date.strftime('%Y%m%d')}-{order_idx + 1:04d}"
            records.append(
                {
                    "order_id": order_id,
                    "order_date": order_date.isoformat(),
                    "product_id": str(product["id"]),
                    "channel": rng.choice(channels),
                    "quantity": quantity,
                    "unit_price": unit_price,
                    "discount_amount": discount_amount,
                }
            )

    return records
