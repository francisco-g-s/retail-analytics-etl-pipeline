from pathlib import Path
import pytest
from src.transform import transform_products, transform_sales


def test_transform_products_cleans_and_calculates_cost(tmp_path: Path) -> None:
    raw_products = [
        {
            "id": 1,
            "title": "  Laptop Pro  ",
            "category": "electronics",
            "price": 1000.0,
            "stock": 25,
        },
        # Duplicado con mismo id: debe quedarse el último
        {
            "id": 1,
            "title": "Laptop Pro",
            "category": "electronics",
            "price": 1200.0,
            "stock": 18,
        },
        # Inválido: precio cero o negativo
        {
            "id": 2,
            "title": "Producto Roto",
            "category": "home",
            "price": 0.0,
            "stock": 10,
        },
        # Inválido: sin categoría
        {
            "id": 3,
            "title": "Sin Categoria",
            "category": "",
            "price": 50.0,
            "stock": 5,
        },
    ]

    df = transform_products(raw_products, tmp_path)

    assert df.height == 1
    assert (tmp_path / "dim_productos.parquet").exists()
    row = df.row(0, named=True)
    assert row["product_id"] == "1"
    assert row["product_name"] == "Laptop Pro"
    assert row["unit_cost"] == pytest.approx(1200.0 * 0.62, rel=1e-2)
    assert row["stock"] == 18


def test_transform_sales_filters_and_computes_metrics(tmp_path: Path) -> None:
    raw_products = [
        {
            "id": 10,
            "title": "Auriculares",
            "category": "audio",
            "price": 100.0,
            "stock": 40,
        }
    ]
    products_df = transform_products(raw_products, tmp_path)

    raw_sales = [
        # Válida: 2 x 100 = 200, descuento 20 -> net_revenue = 180
        # unit_cost = 62 -> coste total = 124 -> gross_margin = 56
        {
            "order_id": "ORD-20260101-0001",
            "order_date": "2026-01-01",
            "product_id": "10",
            "channel": "Web",
            "quantity": 2,
            "unit_price": 100.0,
            "discount_amount": 20.0,
        },
        # Inválida: producto inexistente
        {
            "order_id": "ORD-20260101-0002",
            "order_date": "2026-01-01",
            "product_id": "999",
            "channel": "Mobile App",
            "quantity": 1,
            "unit_price": 50.0,
            "discount_amount": 0.0,
        },
        # Inválida: cantidad cero
        {
            "order_id": "ORD-20260101-0003",
            "order_date": "2026-01-01",
            "product_id": "10",
            "channel": "Web",
            "quantity": 0,
            "unit_price": 100.0,
            "discount_amount": 0.0,
        },
    ]

    sales_df = transform_sales(raw_sales, products_df, tmp_path)

    assert sales_df.height == 1
    assert (tmp_path / "fact_ventas.parquet").exists()
    row = sales_df.row(0, named=True)
    assert row["order_id"] == "ORD-20260101-0001"
    assert row["net_revenue"] == pytest.approx(180.0)
    assert row["gross_margin"] == pytest.approx(56.0)