# Retail Analytics & Pricing ETL Pipeline

> **Live Dashboard:** [Ver Demo en Streamlit](#) *(Añade aquí la URL pública de Streamlit Community Cloud una vez desplegado)*

Pipeline de datos **End-to-End** automatizado que ingesta información de catálogo desde una API pública (**DummyJSON**), simula operaciones comerciales, limpia y valida registros con **Polars** y **Parquet**, almacena un modelo dimensional en **PostgreSQL (Supabase)** y expone métricas de negocio y calidad del dato en un cuadro de mando interactivo con **Streamlit** y **Plotly**.


## Vista Previa del Dashboard

### Captura de la Interfaz
![Interfaz del Dashboard](./docs/retail_etl_interface.png)

### Demo en Vídeo (33s)
* [Ver vídeo demostración de uso (33s)](./docs/video_interfaz_retail_etl.mp4)

## Arquitectura y Stack Tecnológico

```text
[API DummyJSON + Simulador]
        │
        ▼
1. EXTRACT (httpx) ──────────────► data/raw/products_raw.json (Capa Bronze)
        │
        ▼
2. TRANSFORM (Polars + pytest) ──► data/processed/*.parquet (Capa Silver)
        │
        ▼
3. LOAD (psycopg / SQL Upserts) ──► PostgreSQL en Supabase (Capa Gold - bi_sales)
        │
        ├──► Automatización: GitHub Actions (Cron diario + ejecución manual)
        └──► Visualización: Dashboard interactivo en Streamlit + Plotly
```

```mermaid
flowchart LR
    subgraph SRC["Fuentes de datos"]
        API["API DummyJSON<br/>Catálogo de productos"]
        SIM["Simulador de ventas<br/>Web · Mobile App · Marketplace"]
    end

    subgraph ETL["Pipeline ETL (src/)"]
        EXT["1. EXTRACT (httpx)<br/>data/raw/products_raw.json<br/>"]
        TRF["2. TRANSFORM (Polars)<br/>Validación, deduplicación y métricas<br/>data/processed/*.parquet<br/>"]
        TST["Pruebas unitarias (pytest)<br/>Validación de reglas"]
        LOD["3. LOAD (psycopg)<br/>Upserts idempotentes<br/>ON CONFLICT DO UPDATE"]
    end

    subgraph DB["Supabase (PostgreSQL)"]
        SCH["Esquema bi_sales<br/>"]
        DIM["dim_productos"]
        FCT["fact_ventas"]
        AUD["etl_runs<br/>RUNNING · SUCCESS · FAILED"]
    end

    subgraph OUT["Consumo y automatización"]
        DASH["Dashboard Streamlit + Plotly<br/>KPIs, pricing, stock y auditoría"]
        GHA["GitHub Actions<br/>Ejecución diaria y manual"]
        DOC["Docker Compose<br/>Servicios etl y dashboard"]
    end

    API --> EXT
    SIM --> EXT
    EXT --> TRF
    TRF -.-> TST
    TRF --> LOD
    LOD --> SCH
    SCH --> DIM
    SCH --> FCT
    LOD --> AUD
    DIM --> DASH
    FCT --> DASH
    AUD --> DASH
    GHA -.-> ETL
    DOC -.-> ETL
    DOC -.-> DASH
```

## ¿Qué problema resuelve este proyecto?

En entornos de comercio electrónico, los equipos de negocio y datos necesitan monitorizar diariamente el rendimiento comercial, los márgenes reales tras descuentos, la cobertura de inventario y la fiabilidad del propio pipeline sin depender de hojas de cálculo manuales ni datos inconsistentes.

Este proyecto implementa un flujo automatizado, testeado y reproducible que:
1. **Ingesta datos de catálogo** desde una API REST pública y simula transacciones comerciales multicanal (`Web`, `Mobile App`, `Marketplace`).
2. **Valida y transforma** los datos con **Polars**, aplicando reglas de calidad (control de precios negativos, nulos, referencias válidas y deduplicación) y guardando salidas tipadas en formato columnar **Parquet** (*Data Lakehouse* ligero).
3. **Modela y carga en PostgreSQL** sobre el esquema `bi_sales` (`dim_productos`, `fact_ventas` y `etl_runs`) mediante *upserts* idempotentes y trazabilidad de ejecuciones.
4. **Automatiza la ejecución diaria** mediante **GitHub Actions** y ofrece visualización interactiva en **Streamlit** junto con empaquetado en **Docker**.

---

## Arquitectura y Stack Tecnológico

```text
[API DummyJSON + Simulador]
        │
        ▼
1. EXTRACT (httpx) ──────────────► data/raw/products_raw.json (Capa Bronze)
        │
        ▼
2. TRANSFORM (Polars + pytest) ──► data/processed/*.parquet (Capa Silver)
        │
        ▼
3. LOAD (psycopg / SQL Upserts) ──► PostgreSQL en Supabase (Capa Gold - bi_sales)
        │
        ├──► Automatización: GitHub Actions (Cron diario + ejecución manual)
        └──► Visualización: Dashboard interactivo en Streamlit + Plotly
```


## Estructura del Proyecto

retail-analytics-etl-pipeline
├── .github/
│   └── workflows/
│       └── etl.yml            # Automatización diaria programada
├── data/
│   ├── raw/                   # Datos crudos o de muestra
│   └── processed/             # Archivos .parquet generados por Polars
├── sql/
│   ├── 01_schema.sql          # Creación de tablas en Supabase (PostgreSQL)
│   └── 02_analytics.sql       # Consultas SQL de análisis de negocio
├── src/
│   ├── config.py              # Lee variables de entorno (ej. DATABASE_URL)
│   ├── extract.py             # Trae datos de la API / fuente
│   ├── transform.py           # Limpia, valida y calcula métricas con Polars
│   ├── load.py                # Inserta/actualiza en PostgreSQL y registra auditoría
│   └── main.py                # Coordina extract -> transform -> load en orden
├── dashboard/
│   └── app.py                 # Interfaz visual con Streamlit y Plotly
├── tests/
│   └── test_transform.py      # Pruebas unitarias con pytest
├── Dockerfile                 # Cómo se construye la imagen con Python + librerías
├── docker-compose.yml         # Define los servicios (etl y dashboard)
├── .dockerignore              # Evita meter basura (.env, venv, .git) en la imagen
├── .env.example               # Plantilla de variables de entorno (sin claves reales)
├── .gitignore                 # Evita subir .env o archivos innecesarios a GitHub
├── requirements.txt           # Lista de librerías de Python
└── README.md                  # Explicación del proyecto para GitHub



**Cómo funciona el pipeline paso a paso:**
1. **`config.py`:** Carga y valida `DATABASE_URL`, `API_PRODUCTS_URL` y las rutas `data/raw` y `data/processed`, creando las carpetas si no existen.
 
2. **`extract.py`:** Descarga el catálogo de productos desde la API a `data/raw/products_raw.json` y simula pedidos diarios multicanal (`Web`, `Mobile App`, `Marketplace`).

3. **`transform.py`:** Limpia, valida y deduplica productos y ventas con **Polars**, calcula `unit_cost`, `net_revenue` y `gross_margin`, y guarda `dim_productos.parquet` y fact_ventas.parquet` en `data/processed/`.
 
4. **`load.py`:** Registra el inicio de la ejecución en `bi_sales.etl_runs` (`RUNNING`), realiza *upserts* idempotentes en `dim_productos` y `fact_ventas` vía `psycopg`, y actualiza la auditoría a `SUCCESS` o `FAILED`.

5. **`main.py`:** Orquesta todo el ciclo `extract → transform → load` con registro de logs.
 
6. **`dashboard/app.py`:** Lee las tablas de `bi_sales` en Supabase y presenta KPIs, gráficos con **Plotly**, análisis de cobertura de stock, controles de calidad de datos e historial de ejecuciones ETL en **Streamlit**.



## Instalación y Ejecución en Local
Clonar el repositorio y crear entorno virtual:

git clone [https://github.com/francisco-g-s/ .git](https://github.com/TU_USUARIO/ecommerce-data-pipeline.git)
cd ecommerce-data-pipeline
python -m venv .venv
source .venv/bin/activate  # En Windows: .venv\Scripts\activate
pip install -r requirements.txt

## Comandos
Este comando ejecuta de golpe la primera parte del pipeline (extracción y transformación) sin tener que tocar todavía la base de datos de Supabase, genera datos FAKE de productos:

python -c "from pathlib import Path; from src.extract import fetch_products, simulate_sales; from src.transform import transform_products, transform_sales; prods = fetch_products('https://dummyjson.com/products?limit=100', Path('data/raw')); sales = simulate_sales(prods); df_p = transform_products(prods, Path('data/processed')); df_v = transform_sales(sales, df_p, Path('data/processed')); print('Productos:', df_p.height, '| Ventas:', df_v.height)"

## Configurar variables de entorno:
Crea un archivo .env a partir de .env.example:

DATABASE_URL=postgresql://postgres:TU_CONTRASEÑA@db.TU_PROYECTO.supabase.co:5432/postgres?sslmode=require
API_PRODUCTS_URL=[https://dummyjson.com/products?limit=100](https://dummyjson.com/products?limit=100)
RAW_DATA_DIR=data/raw
PROCESSED_DATA_DIR=data/processed

## Preparar la base de datos en Supabase:
Ejecuta sql/01_schema.sql en el SQL Editor de Supabase para crear el esquema bi_sales y las tablas etl_runs, dim_productos y fact_ventas.

## Ejecutar pruebas, pipeline y dashboard:
pytest
python -m src.main
streamlit run dashboard/app.py

## Docker y Automatización
## Cada vez que ejecutas docker compose --profile etl run --rm etl, se crea un contenedor temporal que descarga el catálogo de la API, simula ventas, limpia y valida los datos con Polars en archivos Parquet y realiza una carga idempotente (upserts) en Supabase registrando la auditoría en bi_sales.etl_runs. Al finalizar el flujo, el contenedor se elimina automáticamente y los datos quedan disponibles en PostgreSQL para visualizarse en el dashboard de Streamlit.
Ejecutar el ETL en Docker:   
docker compose --profile etl run --rm etl

## Levantar el dashboard en local con Docker:  ( http://localhost:8501 )
docker compose up -d dashboard

## Ejecutar pruebas unitarias en Docker:
docker compose --profile etl run --rm etl pytest


Esta apliación está actualmente desplegada en Streamlib Cloud, por lo que la parte de docker y workflow solo funcionan en local, ya que no están desplegadas. 
