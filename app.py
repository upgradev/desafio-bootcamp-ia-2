"""Aplicação principal Data Pilot (Streamlit)."""

from __future__ import annotations

import streamlit as st

from src.agent import ask_data_pilot
from src.charts import build_monthly_revenue_chart, build_top_cities_chart
from src.data_prep import load_clean_sales
from src.metrics import (
    get_average_revenue_per_customer,
    get_average_ticket,
    get_cancellation_rate,
    get_categories,
    get_monthly_revenue,
    get_top_cities,
    get_total_orders,
    get_total_revenue,
    get_unique_customers,
)


def format_brl(value: float) -> str:
    """Formata um número no padrão monetário brasileiro (R$ 1.234,56)."""
    formatted = f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {formatted}"


@st.cache_data
def get_dataset():
    """Carrega os dados limpos em cache para o painel e o chat."""
    return load_clean_sales()


def render_dashboard(df) -> None:
    """Renderiza o menu de Painel de Vendas."""
    st.title("Data Pilot — Painel de Vendas")
    st.caption("Métricas calculadas em Python sobre pedidos concluídos (fonte: data/sales_clean.csv).")

    categories = ["Todas"] + get_categories(df)
    selected_category = st.selectbox("Filtrar por categoria", categories, index=0)
    category_arg = None if selected_category == "Todas" else selected_category

    total_revenue = get_total_revenue(df, category=category_arg)
    total_orders = get_total_orders(df, category=category_arg)
    average_ticket = get_average_ticket(df, category=category_arg)
    unique_customers = get_unique_customers(df, category=category_arg)
    avg_rev_customer = get_average_revenue_per_customer(df, category=category_arg)
    cancellation_rate = get_cancellation_rate(df, category=category_arg)

    col1, col2, col3 = st.columns(3)
    col1.metric("Receita Total", format_brl(total_revenue))
    col2.metric("Pedidos Concluídos", f"{total_orders}")
    col3.metric("Ticket Médio", format_brl(average_ticket))

    col4, col5, col6 = st.columns(3)
    col4.metric("Clientes Únicos", f"{unique_customers}")
    col5.metric("Receita Média / Cliente", format_brl(avg_rev_customer))
    col6.metric("Taxa de Cancelamento", f"{cancellation_rate:.2f}%".replace(".", ","))

    st.divider()

    monthly_df = get_monthly_revenue(df, category=category_arg)
    top_cities_df = get_top_cities(df, limit=5, category=category_arg)

    chart_col1, chart_col2 = st.columns(2)
    with chart_col1:
        st.plotly_chart(build_monthly_revenue_chart(monthly_df), use_container_width=True)
    with chart_col2:
        st.plotly_chart(build_top_cities_chart(top_cities_df), use_container_width=True)

    with st.expander("Visualizar dados limpos filtrados"):
        if category_arg:
            view_df = df[df["category"] == category_arg]
        else:
            view_df = df
        st.dataframe(view_df, use_container_width=True, hide_index=True)


def render_chat(df) -> None:
    """Renderiza o menu de Conversa com os Dados via OpenRouter."""
    st.title("Data Pilot — Conversa com os Dados")
    st.caption(
        "Regra de ouro: o Python calcula todas as métricas por ferramentas; "
        "a IA apenas escolhe qual função chamar e explica os números."
    )

    if "chat_messages" not in st.session_state:
        st.session_state.chat_messages = []

    st.markdown("**Exemplos de perguntas:**")
    sample_questions = [
        "Qual é a receita total, o número de pedidos e o ticket médio?",
        "Qual foi a receita média por cliente e a taxa de cancelamento?",
        "Quais são as 5 cidades que mais vendem?",
        "Como foram as vendas entre 2026-03-01 e 2026-05-31?",
    ]
    btn_cols = st.columns(2)
    chosen_sample = None
    for idx, sample in enumerate(sample_questions):
        if btn_cols[idx % 2].button(sample, key=f"sample_{idx}", use_container_width=True):
            chosen_sample = sample

    for msg in st.session_state.chat_messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg.get("tools"):
                with st.expander("Ferramentas Python chamadas pelo agente"):
                    for tool in msg["tools"]:
                        st.markdown(f"- **`{tool['name']}`** — argumentos: `{tool['arguments']}`")
                        st.json(tool["result"])

    prompt = st.chat_input("Faça uma pergunta em português sobre as vendas...")
    user_question = chosen_sample or prompt
    if not user_question:
        return

    st.session_state.chat_messages.append({"role": "user", "content": user_question})
    with st.chat_message("user"):
        st.markdown(user_question)

    with st.chat_message("assistant"):
        with st.spinner("Consultando ferramentas Python e gerando explicação..."):
            history = [
                {"role": m["role"], "content": m["content"]}
                for m in st.session_state.chat_messages[:-1]
            ]
            response = ask_data_pilot(question=user_question, df=df, history=history)

        st.markdown(response.answer)
        if response.tools_called:
            with st.expander("Ferramentas Python chamadas pelo agente"):
                for tool in response.tools_called:
                    st.markdown(f"- **`{tool['name']}`** — argumentos: `{tool['arguments']}`")
                    st.json(tool["result"])

    st.session_state.chat_messages.append(
        {
            "role": "assistant",
            "content": response.answer,
            "tools": response.tools_called,
        }
    )


def main() -> None:
    st.set_page_config(
        page_title="Data Pilot",
        page_icon="📊",
        layout="wide",
    )

    df = get_dataset()

    with st.sidebar:
        st.header("Data Pilot")
        menu = st.radio(
            "Navegação",
            ["Painel de Vendas", "Conversa com os Dados"],
            index=0,
        )
        st.divider()
        st.info(
            "Arquitetura em camadas:\n"
            "1. Limpeza (`src/data_prep.py`)\n"
            "2. Métricas (`src/metrics.py`)\n"
            "3. Painel (`src/charts.py`)\n"
            "4. Agente OpenRouter (`src/agent.py`)"
        )

    if menu == "Painel de Vendas":
        render_dashboard(df)
    else:
        render_chat(df)


if __name__ == "__main__":
    main()
