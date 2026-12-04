# Retail Analytics & Pricing ETL Pipeline

> **Live Dashboard:** [Probar Demo en Streamlit](https://retail-etl-dashboard.streamlit.app/)  
> URL directa: `https://retail-etl-dashboard.streamlit.app/`

Pipeline de datos **End-to-End** automatizado que ingesta información de catálogo desde una API pública (**DummyJSON**), simula operaciones comerciales, limpia y valida registros con **Polars** y **Parquet**, almacena un modelo dimensional en **PostgreSQL (Supabase)** y expone métricas de negocio y calidad del dato en un cuadro de mando interactivo con **Streamlit** y **Plotly**.


## Vista Previa del Dashboard

### Captura de la Interfaz
![Interfaz del Dashboard](./docs/retail_etl_interface.png)

### Demo en Vídeo (33s)
![Demo de la interfaz](./docs/video_interfaz_retail_etl.gif)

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

## Estructura del Proyecto

```text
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
│   └── test_transform.py      # Prueba unitaria con pytest
├── Dockerfile                 # Imagen Python y librerias
├── docker-compose.yml         # Define los servicios (etl y dashboard)
├── .dockerignore              
├── .env.example               
├── .gitignore                 
├── requirements.txt           # Lista de dependencias
└── README.md                  
```


**Cómo funciona el pipeline paso a paso:**
1. **`config.py`:** Carga y valida `DATABASE_URL`, `API_PRODUCTS_URL` y las rutas `data/raw` y `data/processed`, creando las carpetas si no existen.
 
2. **`extract.py`:** Descarga el catálogo de productos desde la API a `data/raw/products_raw.json` y simula pedidos diarios multicanal (`Web`, `Mobile App`, `Marketplace`).

3. **`transform.py`:** Limpia, valida y deduplica productos y ventas con **Polars**, calcula `unit_cost`, `net_revenue` y `gross_margin`, y guarda `dim_productos.parquet` y fact_ventas.parquet` en `data/processed/`.
 
4. **`load.py`:** Registra el inicio de la ejecución en `bi_sales.etl_runs` (`RUNNING`), realiza *upserts* idempotentes en `dim_productos` y `fact_ventas` vía `psycopg`, y actualiza la auditoría a `SUCCESS` o `FAILED`.

5. **`main.py`:** Orquesta todo el ciclo `extract → transform → load` con registro de logs.
 
6. **`dashboard/app.py`:** Lee las tablas de `bi_sales` en Supabase y presenta KPIs, gráficos con **Plotly**, análisis de cobertura de stock, controles de calidad de datos e historial de ejecuciones ETL en **Streamlit**.



## Instalación y Ejecución en Local

> **Nota sobre el despliegue:** El dashboard ya está publicado en **Streamlit Community Cloud**. Los comandos de esta sección son para ejecutar el proyecto en tu máquina; **Docker Compose** y el **workflow de GitHub Actions** no corren dentro de Streamlit Community Cloud (en Cloud solo se sirve la aplicación web).

### 1. Clonar el repositorio y preparar el entorno

```bash
git clone [https://github.com/francisco-g-s/retail-analytics-etl-pipeline.git](https://github.com/francisco-g-s/retail-analytics-etl-pipeline.git)
cd retail-analytics-etl-pipeline
python -m venv .venv
source .venv/bin/activate  # En Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configurar variables de entorno

Crea un archivo `.env` a partir de `.env.example`:

```env
DATABASE_URL=postgresql://postgres:TU_CONTRASEÑA@db.TU_PROYECTO.supabase.co:5432/postgres?sslmode=require
API_PRODUCTS_URL=[https://dummyjson.com/products?limit=100](https://dummyjson.com/products?limit=100)
RAW_DATA_DIR=data/raw
PROCESSED_DATA_DIR=data/processed
```

### 3. Preparar la base de datos en Supabase

Ejecuta `sql/01_schema.sql` en el **SQL Editor** de Supabase para crear el esquema `bi_sales` y las tablas `etl_runs`, `dim_productos` y `fact_ventas`.

### 4. Probar extracción y transformación sin tocar Supabase (opcional)

Ejecuta de una vez la extracción desde la API, la simulación de ventas y las transformaciones con Polars generando los archivos en `data/raw` y `data/processed`:

```bash
python -c "from pathlib import Path; from src.extract import fetch_products, simulate_sales; from src.transform import transform_products, transform_sales; prods = fetch_products('[https://dummyjson.com/products?limit=100](https://dummyjson.com/products?limit=100)', Path('data/raw')); sales = simulate_sales(prods); df_p = transform_products(prods, Path('data/processed')); df_v = transform_sales(sales, df_p, Path('data/processed')); print('Productos:', df_p.height, '| Ventas:', df_v.height)"
```

### 5. Ejecutar pruebas, pipeline completo y dashboard en local

```bash
pytest
python -m src.main
streamlit run dashboard/app.py
```

### 6. Ejecución con Docker (solo en local)

Con `docker compose --profile etl run --rm etl` se levanta un contenedor temporal que extrae el catálogo, simula ventas, limpia y valida con Polars en Parquet y hace *upserts* idempotentes en Supabase registrando el estado en `bi_sales.etl_runs`. Al terminar, el contenedor se elimina automáticamente.

```bash
# Ejecutar el ETL en Docker
docker compose --profile etl run --rm etl

# Levantar el dashboard en local con Docker (http://localhost:8501)
docker compose up -d dashboard


## ⚠️ Observaciones y Avisos

- **Plan gratuito y arranque en frío:** La aplicación está desplegada en el plan gratuito de Streamlit Community Cloud. Si lleva un tiempo inactiva, el primer acceso puede tardar unos segundos en despertar (normalmente de 10 a 20 segundos).

# Ejecutar pruebas unitarias dentro del contenedor ETL
docker compose --profile etl run --rm etl pytest
```
