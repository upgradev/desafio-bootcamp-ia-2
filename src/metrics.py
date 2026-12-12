"""Camada 2: Funções puras de cálculo das métricas de negócio."""

from __future__ import annotations

from typing import Optional

import pandas as pd

COMPLETED_STATUS = "concluido"
CANCELLED_STATUS = "cancelado"


def _apply_filters(
    df: pd.DataFrame,
    category: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> pd.DataFrame:
    """Filtra o DataFrame por categoria e/ou intervalo de datas (YYYY-MM-DD)."""
    filtered = df.copy()

    if category and category.strip().lower() not in ("todas", "all", ""):
        target = category.strip().lower()
        filtered = filtered[filtered["category"].str.lower() == target]

    if start_date:
        start_ts = pd.to_datetime(start_date, errors="coerce")
        if pd.notna(start_ts):
            filtered = filtered[filtered["order_date"] >= start_ts]

    if end_date:
        end_ts = pd.to_datetime(end_date, errors="coerce")
        if pd.notna(end_ts):
            filtered = filtered[filtered["order_date"] <= end_ts]

    return filtered


def _completed_orders(
    df: pd.DataFrame,
    category: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> pd.DataFrame:
    """Retorna apenas os pedidos concluídos dentro dos filtros informados."""
    scoped = _apply_filters(df, category=category, start_date=start_date, end_date=end_date)
    return scoped[scoped["status"] == COMPLETED_STATUS]


def get_categories(df: pd.DataFrame) -> list[str]:
    """Lista ordenada das categorias disponíveis."""
    return sorted(df["category"].dropna().unique().tolist())


def get_total_revenue(
    df: pd.DataFrame,
    category: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> float:
    """Receita total considerando apenas pedidos concluídos."""
    completed = _completed_orders(df, category=category, start_date=start_date, end_date=end_date)
    return round(float(completed["revenue"].sum()), 2)


def get_total_orders(
    df: pd.DataFrame,
    category: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> int:
    """Quantidade total de pedidos concluídos."""
    completed = _completed_orders(df, category=category, start_date=start_date, end_date=end_date)
    return int(completed["order_id"].nunique())


def get_average_ticket(
    df: pd.DataFrame,
    category: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> float:
    """Ticket médio dos pedidos concluídos (receita / pedidos)."""
    orders = get_total_orders(df, category=category, start_date=start_date, end_date=end_date)
    if orders == 0:
        return 0.0
    revenue = get_total_revenue(df, category=category, start_date=start_date, end_date=end_date)
    return round(revenue / orders, 2)


def get_unique_customers(
    df: pd.DataFrame,
    category: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> int:
    """Quantidade de clientes únicos em pedidos concluídos."""
    completed = _completed_orders(df, category=category, start_date=start_date, end_date=end_date)
    return int(completed["customer_id"].nunique())


def get_average_revenue_per_customer(
    df: pd.DataFrame,
    category: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> float:
    """Melhoria: Receita média por cliente único em pedidos concluídos."""
    customers = get_unique_customers(df, category=category, start_date=start_date, end_date=end_date)
    if customers == 0:
        return 0.0
    revenue = get_total_revenue(df, category=category, start_date=start_date, end_date=end_date)
    return round(revenue / customers, 2)


def get_cancellation_rate(
    df: pd.DataFrame,
    category: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> float:
    """Taxa de cancelamento (%) sobre o total de pedidos no escopo."""
    scoped = _apply_filters(df, category=category, start_date=start_date, end_date=end_date)
    total = int(scoped["order_id"].nunique())
    if total == 0:
        return 0.0
    cancelled = int(scoped.loc[scoped["status"] == CANCELLED_STATUS, "order_id"].nunique())
    return round((cancelled / total) * 100.0, 2)


def get_monthly_revenue(
    df: pd.DataFrame,
    category: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> pd.DataFrame:
    """Receita e pedidos concluídos agrupados por mês (YYYY-MM)."""
    completed = _completed_orders(df, category=category, start_date=start_date, end_date=end_date)
    if completed.empty:
        return pd.DataFrame(columns=["month", "revenue", "orders"])

    monthly = (
        completed.assign(month=completed["order_date"].dt.to_period("M").astype(str))
        .groupby("month", as_index=False)
        .agg(
            revenue=("revenue", "sum"),
            orders=("order_id", "nunique"),
        )
        .sort_values("month")
        .reset_index(drop=True)
    )
    monthly["revenue"] = monthly["revenue"].round(2)
    return monthly


def get_top_cities(
    df: pd.DataFrame,
    limit: int = 5,
    category: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> pd.DataFrame:
    """Melhoria: Top N cidades com maior receita em pedidos concluídos."""
    completed = _completed_orders(df, category=category, start_date=start_date, end_date=end_date)
    if completed.empty:
        return pd.DataFrame(columns=["city", "revenue", "orders"])

    top = (
        completed.groupby("city", as_index=False)
        .agg(
            revenue=("revenue", "sum"),
            orders=("order_id", "nunique"),
        )
        .sort_values(by=["revenue", "orders"], ascending=[False, False])
        .head(max(1, int(limit)))
        .reset_index(drop=True)
    )
    top["revenue"] = top["revenue"].round(2)
    return top


def get_sales_summary_by_period(
    df: pd.DataFrame,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    category: Optional[str] = None,
) -> dict:
    """Resumo consolidado de vendas para um período e categoria opcionais."""
    return {
        "category": category if category else "Todas",
        "start_date": start_date or str(df["order_date"].min().date()),
        "end_date": end_date or str(df["order_date"].max().date()),
        "total_revenue": get_total_revenue(df, category=category, start_date=start_date, end_date=end_date),
        "total_orders": get_total_orders(df, category=category, start_date=start_date, end_date=end_date),
        "average_ticket": get_average_ticket(df, category=category, start_date=start_date, end_date=end_date),
        "unique_customers": get_unique_customers(df, category=category, start_date=start_date, end_date=end_date),
        "average_revenue_per_customer": get_average_revenue_per_customer(
            df, category=category, start_date=start_date, end_date=end_date
        ),
        "cancellation_rate_pct": get_cancellation_rate(
            df, category=category, start_date=start_date, end_date=end_date
        ),
    }
