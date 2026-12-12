"""Camada 3: Gráficos interativos com Plotly."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


def build_monthly_revenue_chart(monthly_df: pd.DataFrame) -> go.Figure:
    """Cria o gráfico de receita mensal (pedidos concluídos)."""
    if monthly_df.empty:
        fig = go.Figure()
        fig.update_layout(
            title="Receita por Mês",
            annotations=[
                {
                    "text": "Sem dados concluídos para os filtros selecionados.",
                    "xref": "paper",
                    "yref": "paper",
                    "showarrow": False,
                    "font": {"size": 14},
                }
            ],
        )
        return fig

    fig = px.bar(
        monthly_df,
        x="month",
        y="revenue",
        text_auto=".2s",
        title="Receita Mensal (Pedidos Concluídos)",
        labels={"month": "Mês", "revenue": "Receita (R$)"},
    )
    fig.update_traces(
        marker_color="#2563EB",
        hovertemplate="<b>Mês:</b> %{x}<br><b>Receita:</b> R$ %{y:,.2f}<extra></extra>",
    )
    fig.update_layout(
        xaxis_title="Mês",
        yaxis_title="Receita (R$)",
        yaxis_tickprefix="R$ ",
        template="plotly_white",
        margin=dict(l=20, r=20, t=50, b=20),
    )
    return fig


def build_top_cities_chart(cities_df: pd.DataFrame) -> go.Figure:
    """Melhoria: Cria o gráfico horizontal das 5 cidades que mais vendem."""
    if cities_df.empty:
        fig = go.Figure()
        fig.update_layout(
            title="Top 5 Cidades por Receita",
            annotations=[
                {
                    "text": "Sem dados concluídos para os filtros selecionados.",
                    "xref": "paper",
                    "yref": "paper",
                    "showarrow": False,
                    "font": {"size": 14},
                }
            ],
        )
        return fig

    ordered = cities_df.sort_values("revenue", ascending=True)
    fig = px.bar(
        ordered,
        x="revenue",
        y="city",
        orientation="h",
        text="revenue",
        title="Top 5 Cidades que Mais Vendem (Pedidos Concluídos)",
        labels={"city": "Cidade", "revenue": "Receita (R$)"},
    )
    fig.update_traces(
        marker_color="#0D9488",
        texttemplate="R$ %{x:,.2f}",
        textposition="outside",
        hovertemplate="<b>Cidade:</b> %{y}<br><b>Receita:</b> R$ %{x:,.2f}<extra></extra>",
    )
    fig.update_layout(
        xaxis_title="Receita (R$)",
        yaxis_title="",
        xaxis_tickprefix="R$ ",
        template="plotly_white",
        margin=dict(l=20, r=40, t=50, b=20),
    )
    return fig
