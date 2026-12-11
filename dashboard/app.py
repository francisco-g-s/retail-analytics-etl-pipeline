import os
from dotenv import load_dotenv
import numpy as np
import pandas as pd
import plotly.express as px
import psycopg
import streamlit as st
import time
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.main import run_pipeline

load_dotenv(override=True)

st.set_page_config(
    page_title="Retail Analytics, Pricing & Data Quality BI",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)


def get_database_url() -> str:
    url = os.getenv("DATABASE_URL", "").strip()
    if url:
        return url

    try:
        if "DATABASE_URL" in st.secrets and st.secrets["DATABASE_URL"]:
            return str(st.secrets["DATABASE_URL"]).strip()
    except Exception:
        pass

    st.error("Falta configurar `DATABASE_URL` en el archivo `.env` o en `st.secrets`.")
    st.stop()


@st.cache_data(ttl=60, show_spinner="Consultando tablas y métricas en Supabase...")
def load_dashboard_data(database_url: str) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    sales_query = """
        SELECT
            f.order_id,
            f.order_date,
            f.product_id,
            p.product_name,
            p.category,
            f.channel,
            f.quantity,
            f.unit_price,
            p.unit_cost,
            f.discount_amount,
            f.net_revenue,
            f.gross_margin,
            f.updated_at AS sale_updated_at
        FROM bi_sales.fact_ventas f
        JOIN bi_sales.dim_productos p
            ON f.product_id = p.product_id
        ORDER BY f.order_date ASC, f.order_id ASC;
    """

    stock_query = """
        SELECT
            p.product_id,
            p.product_name,
            p.category,
            p.stock,
            p.unit_cost,
            p.updated_at AS product_updated_at,
            COALESCE(COUNT(DISTINCT f.order_id), 0) AS orders_count,
            COALESCE(SUM(f.quantity), 0) AS units_sold,
            COALESCE(SUM(f.quantity * f.unit_price), 0) AS gross_revenue,
            COALESCE(SUM(f.discount_amount), 0) AS discount_total,
            COALESCE(SUM(f.net_revenue), 0) AS net_revenue,
            COALESCE(SUM(f.gross_margin), 0) AS gross_margin,
            AVG(f.unit_price) AS avg_selling_price
        FROM bi_sales.dim_productos p
        LEFT JOIN bi_sales.fact_ventas f
            ON p.product_id = f.product_id
        GROUP BY
            p.product_id,
            p.product_name,
            p.category,
            p.stock,
            p.unit_cost,
            p.updated_at
        ORDER BY p.stock ASC, net_revenue DESC;
    """

    runs_query = """
        SELECT
            run_id,
            started_at,
            finished_at,
            status,
            rows_processed,
            error_message
        FROM bi_sales.etl_runs
        ORDER BY run_id DESC
        LIMIT 30;
    """

    with psycopg.connect(database_url) as conn:
        df_sales = pd.read_sql(sales_query, conn)
        df_stock = pd.read_sql(stock_query, conn)
        df_runs = pd.read_sql(runs_query, conn)

    if not df_sales.empty:
        df_sales["order_date"] = pd.to_datetime(df_sales["order_date"])
        df_sales["sale_updated_at"] = pd.to_datetime(df_sales["sale_updated_at"], errors="coerce")
        df_sales["gross_revenue"] = df_sales["quantity"] * df_sales["unit_price"]
        df_sales["total_cost_sold"] = df_sales["quantity"] * df_sales["unit_cost"]
        df_sales["discount_rate_pct"] = np.where(
            df_sales["gross_revenue"] > 0,
            (df_sales["discount_amount"] / df_sales["gross_revenue"]) * 100,
            0.0,
        )
        df_sales["margin_pct"] = np.where(
            df_sales["net_revenue"] > 0,
            (df_sales["gross_margin"] / df_sales["net_revenue"]) * 100,
            0.0,
        )

    if not df_stock.empty:
        df_stock["product_updated_at"] = pd.to_datetime(df_stock["product_updated_at"], errors="coerce")
        df_stock["stock_value_cost"] = df_stock["stock"] * df_stock["unit_cost"]
        ref_price = np.where(
            df_stock["avg_selling_price"].notna() & (df_stock["avg_selling_price"] > 0),
            df_stock["avg_selling_price"],
            df_stock["unit_cost"],
        )
        df_stock["stock_value_retail_est"] = df_stock["stock"] * ref_price
        df_stock["margin_pct"] = np.where(
            df_stock["net_revenue"] > 0,
            (df_stock["gross_margin"] / df_stock["net_revenue"]) * 100,
            0.0,
        )
        df_stock["discount_rate_pct"] = np.where(
            df_stock["gross_revenue"] > 0,
            (df_stock["discount_total"] / df_stock["gross_revenue"]) * 100,
            0.0,
        )

    if not df_runs.empty:
        df_runs["started_at"] = pd.to_datetime(df_runs["started_at"], errors="coerce")
        df_runs["finished_at"] = pd.to_datetime(df_runs["finished_at"], errors="coerce")
        df_runs["duration_sec"] = (
            df_runs["finished_at"] - df_runs["started_at"]
        ).dt.total_seconds().round(2)

    return df_sales, df_stock, df_runs


def classify_stock_risk(row: pd.Series, window_days: int) -> str:
    daily_velocity = row["units_sold"] / max(window_days, 1)
    if row["stock"] <= 0:
        return "Sin stock (0 uds)"
    if daily_velocity <= 0:
        return "Sin rotación en periodo"
    days_of_cover = row["stock"] / daily_velocity
    if days_of_cover <= 7:
        return "Crítico (<= 7 días)"
    if days_of_cover <= 21:
        return "Vigilar (8-21 días)"
    return "Saludable (> 21 días)"


def main() -> None:
    st.title("Retail Analytics, Pricing & Data Quality Intelligence")
    st.caption(
        "Exploración ampliada sobre `bi_sales.fact_ventas`, `bi_sales.dim_productos` y `bi_sales.etl_runs` en Supabase"
    )

    top_l, top_r = st.columns([5, 1])
    with top_r:
        if st.button("Refrescar datos", use_container_width=True):
            try:
                with st.spinner("Ejecutando pipeline ETL y actualizando Supabase..."):
                    run_pipeline(sales_seed=int(time.time()))
            except Exception as exc:
                st.error(f"Error al refrescar datos desde el ETL: {exc}")
            st.cache_data.clear()
            st.rerun()

    database_url = get_database_url()

    try:
        df_sales, df_stock, df_runs = load_dashboard_data(database_url)
    except Exception as exc:
        st.error(f"Error al consultar Supabase: {exc}")
        st.stop()

    if df_sales.empty:
        st.warning("No hay datos en `bi_sales.fact_ventas`. Ejecuta `python -m src.main`.")
        return

    # Filtros laterales
    st.sidebar.header("Filtros")
    categories = sorted(df_sales["category"].dropna().unique().tolist())
    channels = sorted(df_sales["channel"].dropna().unique().tolist())

    selected_categories = st.sidebar.multiselect(
        "Categorías", options=categories, default=categories
    )
    selected_channels = st.sidebar.multiselect(
        "Canales", options=channels, default=channels
    )

    min_date = df_sales["order_date"].min().date()
    max_date = df_sales["order_date"].max().date()
    date_range = st.sidebar.date_input(
        "Rango de fechas",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date,
    )

    product_query = st.sidebar.text_input(
        "Buscar producto o ID",
        placeholder="Nombre o product_id...",
    ).strip().lower()

    if not selected_categories or not selected_channels:
        st.info("Selecciona al menos una categoría y un canal.")
        return

    filtered = df_sales[
        df_sales["category"].isin(selected_categories)
        & df_sales["channel"].isin(selected_channels)
    ].copy()

    if isinstance(date_range, tuple) and len(date_range) == 2:
        start_d, end_d = date_range
        if start_d > end_d:
            start_d, end_d = end_d, start_d
        filtered = filtered[
            (filtered["order_date"].dt.date >= start_d)
            & (filtered["order_date"].dt.date <= end_d)
        ]
        window_days = max((end_d - start_d).days + 1, 1)
    else:
        window_days = max((max_date - min_date).days + 1, 1)

    if product_query:
        filtered = filtered[
            filtered["product_name"].str.lower().str.contains(product_query, na=False)
            | filtered["product_id"].astype(str).str.lower().str.contains(product_query, na=False)
        ]

    if filtered.empty:
        st.warning("No hay registros que coincidan con los filtros actuales.")
        return

    # KPIs principales
    gross_rev = float(filtered["gross_revenue"].sum())
    total_disc = float(filtered["discount_amount"].sum())
    net_rev = float(filtered["net_revenue"].sum())
    gross_marg = float(filtered["gross_margin"].sum())
    orders_cnt = int(filtered["order_id"].nunique())
    units_cnt = int(filtered["quantity"].sum())

    margin_pct = (gross_marg / net_rev * 100) if net_rev > 0 else 0.0
    disc_pct = (total_disc / gross_rev * 100) if gross_rev > 0 else 0.0
    aov = (net_rev / orders_cnt) if orders_cnt > 0 else 0.0

    k1, k2, k3, k4, k5, k6 = st.columns(6)
    k1.metric("Ingreso Bruto", f"${gross_rev:,.2f}")
    k2.metric("Descuentos", f"-${total_disc:,.2f}", f"{disc_pct:.1f}% s/ bruto")
    k3.metric("Ingreso Neto", f"${net_rev:,.2f}")
    k4.metric("Margen Bruto", f"${gross_marg:,.2f}", f"{margin_pct:.1f}% margen")
    k5.metric("Ticket Medio", f"${aov:,.2f}", f"{orders_cnt:,} pedidos")
    k6.metric("Unidades", f"{units_cnt:,}")

    tab1, tab2, tab3, tab4, tab5 = st.tabs(
        [
            "Resumen y Tendencias",
            "Pricing y Descuentos",
            "Inventario y Catálogo",
            "Detalle de Pedidos",
            "Auditoría ETL y Calidad",
        ]
    )

    with tab1:
        c1, c2 = st.columns([2, 1])

        daily = (
            filtered.groupby("order_date", as_index=False)
            .agg(
                net_revenue=("net_revenue", "sum"),
                gross_margin=("gross_margin", "sum"),
                discount_amount=("discount_amount", "sum"),
                orders=("order_id", "nunique"),
                units=("quantity", "sum"),
            )
            .sort_values("order_date")
        )
        daily["aov"] = np.where(daily["orders"] > 0, daily["net_revenue"] / daily["orders"], 0.0)

        with c1:
            fig_daily = px.line(
                daily,
                x="order_date",
                y=["net_revenue", "gross_margin", "discount_amount"],
                markers=True,
                title="Evolución Diaria: Ingreso Neto, Margen Bruto y Descuentos",
                labels={"order_date": "Fecha", "value": "USD ($)", "variable": "Serie"},
            )
            fig_daily.update_layout(hovermode="x unified")
            st.plotly_chart(fig_daily, use_container_width=True)

        with c2:
            channel_perf = (
                filtered.groupby("channel", as_index=False)
                .agg(
                    orders=("order_id", "nunique"),
                    units=("quantity", "sum"),
                    net_revenue=("net_revenue", "sum"),
                    gross_margin=("gross_margin", "sum"),
                )
                .sort_values("net_revenue", ascending=False)
            )
            channel_perf["margin_pct"] = np.where(
                channel_perf["net_revenue"] > 0,
                (channel_perf["gross_margin"] / channel_perf["net_revenue"]) * 100,
                0.0,
            )
            channel_perf["aov"] = np.where(
                channel_perf["orders"] > 0,
                channel_perf["net_revenue"] / channel_perf["orders"],
                0.0,
            )
            fig_ch = px.bar(
                channel_perf,
                x="channel",
                y="net_revenue",
                hover_data=["orders", "margin_pct", "aov"],
                title="Ingreso Neto por Canal",
                labels={"channel": "Canal", "net_revenue": "Ingreso Neto ($)"},
            )
            st.plotly_chart(fig_ch, use_container_width=True)

        st.subheader("Rendimiento por Canal")
        st.dataframe(channel_perf.round(2), use_container_width=True, hide_index=True)

        st.subheader("Evolución Diaria de Pedidos y Ticket Medio")
        st.dataframe(daily.round(2), use_container_width=True, hide_index=True)

    with tab2:
        cat_df = (
            filtered.groupby("category", as_index=False)
            .agg(
                orders=("order_id", "nunique"),
                units=("quantity", "sum"),
                gross_revenue=("gross_revenue", "sum"),
                discount_amount=("discount_amount", "sum"),
                net_revenue=("net_revenue", "sum"),
                gross_margin=("gross_margin", "sum"),
            )
            .sort_values("net_revenue", ascending=False)
        )
        cat_df["discount_pct"] = np.where(
            cat_df["gross_revenue"] > 0,
            (cat_df["discount_amount"] / cat_df["gross_revenue"]) * 100,
            0.0,
        )
        cat_df["margin_pct"] = np.where(
            cat_df["net_revenue"] > 0,
            (cat_df["gross_margin"] / cat_df["net_revenue"]) * 100,
            0.0,
        )

        p1, p2 = st.columns(2)
        with p1:
            fig_bridge = px.bar(
                cat_df,
                x="category",
                y=["gross_revenue", "net_revenue", "gross_margin"],
                barmode="group",
                title="Ingreso Bruto vs. Ingreso Neto vs. Margen Bruto por Categoría",
                labels={"category": "Categoría", "value": "USD ($)", "variable": "Métrica"},
            )
            st.plotly_chart(fig_bridge, use_container_width=True)

        with p2:
            fig_scatter = px.scatter(
                cat_df,
                x="discount_pct",
                y="margin_pct",
                size="net_revenue",
                color="category",
                hover_name="category",
                title="Descuento Medio (%) vs. Margen Bruto (%) por Categoría",
                labels={
                    "discount_pct": "Descuento s/ Bruto (%)",
                    "margin_pct": "Margen Bruto (%)",
                    "net_revenue": "Ingreso Neto ($)",
                },
            )
            st.plotly_chart(fig_scatter, use_container_width=True)

        st.subheader("Tabla de Rentabilidad y Promociones por Categoría")
        st.dataframe(cat_df.round(2), use_container_width=True, hide_index=True)

    with tab3:
        stock_f = df_stock[df_stock["category"].isin(selected_categories)].copy()
        if product_query:
            stock_f = stock_f[
                stock_f["product_name"].str.lower().str.contains(product_query, na=False)
                | stock_f["product_id"].astype(str).str.lower().str.contains(product_query, na=False)
            ]

        stock_f["coverage_status"] = stock_f.apply(
            lambda r: classify_stock_risk(r, window_days), axis=1
        )

        no_sales_count = int((stock_f["units_sold"] == 0).sum())
        low_stock_count = int((stock_f["stock"] <= 15).sum())
        cost_val = float(stock_f["stock_value_cost"].sum())
        retail_val = float(stock_f["stock_value_retail_est"].sum())

        s1, s2, s3, s4 = st.columns(4)
        s1.metric("Valor Stock a Coste", f"${cost_val:,.2f}")
        s2.metric("Valor Stock Estimado PVP", f"${retail_val:,.2f}")
        s3.metric("SKUs Stock <= 15", low_stock_count)
        s4.metric("SKUs Sin Ventas", no_sales_count)

        st.subheader("Catálogo e Inventario Completo")
        st.dataframe(
            stock_f[
                [
                    "product_id",
                    "product_name",
                    "category",
                    "stock",
                    "coverage_status",
                    "unit_cost",
                    "avg_selling_price",
                    "stock_value_cost",
                    "stock_value_retail_est",
                    "orders_count",
                    "units_sold",
                    "net_revenue",
                    "gross_margin",
                    "margin_pct",
                    "discount_rate_pct",
                    "product_updated_at",
                ]
            ].round(2),
            use_container_width=True,
            hide_index=True,
        )

    with tab4:
        st.subheader(f"Líneas de Venta Filtradas ({len(filtered):,} filas)")
        st.dataframe(
            filtered[
                [
                    "order_id",
                    "order_date",
                    "product_id",
                    "product_name",
                    "category",
                    "channel",
                    "quantity",
                    "unit_price",
                    "unit_cost",
                    "gross_revenue",
                    "discount_amount",
                    "discount_rate_pct",
                    "net_revenue",
                    "gross_margin",
                    "margin_pct",
                    "sale_updated_at",
                ]
            ].round(2),
            use_container_width=True,
            hide_index=True,
        )

    with tab5:
        st.subheader("Controles Rápidos de Calidad de Datos (Sobre Datos Filtrados)")
        neg_margin_rows = filtered[filtered["gross_margin"] < 0]
        high_disc_rows = filtered[filtered["discount_rate_pct"] > 25]
        zero_stock_sold = df_stock[(df_stock["stock"] == 0) & (df_stock["units_sold"] > 0)]

        q1, q2, q3 = st.columns(3)
        q1.metric("Ventas con Margen Negativo", len(neg_margin_rows))
        q2.metric("Líneas con Descuento > 25%", len(high_disc_rows))
        q3.metric("Productos Stock 0 con Ventas", len(zero_stock_sold))

        if not neg_margin_rows.empty:
            st.caption("Ventas con margen bruto negativo:")
            st.dataframe(
                neg_margin_rows[
                    ["order_id", "order_date", "product_name", "quantity", "net_revenue", "gross_margin"]
                ].round(2),
                use_container_width=True,
                hide_index=True,
            )

        st.divider()
        st.subheader("Historial de Ejecuciones (`bi_sales.etl_runs`)")
        if not df_runs.empty:
            success_runs = int((df_runs["status"] == "SUCCESS").sum())
            total_rows_runs = int(df_runs.loc[df_runs["status"] == "SUCCESS", "rows_processed"].sum())
            r1, r2, r3 = st.columns(3)
            r1.metric("Ejecuciones Registradas", len(df_runs))
            r2.metric("Ejecuciones SUCCESS", success_runs)
            r3.metric("Filas Acumuladas (SUCCESS)", f"{total_rows_runs:,}")
            st.dataframe(df_runs, use_container_width=True, hide_index=True)
        else:
            st.info("No hay registros en `bi_sales.etl_runs`.")


if __name__ == "__main__":
    main()
