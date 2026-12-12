"""Camada 4: Agente conversacional via OpenRouter com chamada de ferramentas (sem framework)."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import os
import time
from typing import Any, Callable

from dotenv import load_dotenv
import pandas as pd
import requests

from src.metrics import (
    get_average_revenue_per_customer,
    get_average_ticket,
    get_cancellation_rate,
    get_categories,
    get_monthly_revenue,
    get_sales_summary_by_period,
    get_top_cities,
    get_total_orders,
    get_total_revenue,
    get_unique_customers,
)

load_dotenv()

OPENROUTER_CHAT_URL = "https://openrouter.ai/api/v1/chat/completions"

SYSTEM_PROMPT = """Você é o Data Pilot, um assistente analítico de vendas em português.
Regra principal: O Python calcula e você apenas explica os resultados.
- NUNCA invente, chute ou estime números.
- Sempre use as ferramentas disponíveis para consultar métricas reais antes de responder.
- Todos os valores monetários retornados estão em reais (BRL / R$).
- Se o usuário mencionar uma categoria ou intervalo de datas, passe esses parâmetros para a ferramenta adequada.
- Responda de forma clara, objetiva e em português do Brasil."""

_COMMON_FILTER_PROPERTIES: dict[str, Any] = {
    "category": {
        "type": "string",
        "description": (
            "Categoria opcional para filtrar (ex: 'Eletrônicos', 'Periféricos', "
            "'Móveis', 'Acessórios'). Omita para considerar todas as categorias."
        ),
    },
    "start_date": {
        "type": "string",
        "description": "Data inicial opcional no formato YYYY-MM-DD (ex: '2026-03-01').",
    },
    "end_date": {
        "type": "string",
        "description": "Data final opcional no formato YYYY-MM-DD (ex: '2026-05-31').",
    },
}

TOOLS_SCHEMA: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "get_total_revenue",
            "description": (
                "Calcula a receita total (em R$) considerando apenas pedidos concluídos. "
                "Use para perguntas sobre faturamento total, receita geral ou de uma categoria/período."
            ),
            "parameters": {
                "type": "object",
                "properties": _COMMON_FILTER_PROPERTIES,
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_total_orders",
            "description": (
                "Conta a quantidade de pedidos concluídos. "
                "Use para perguntas sobre quantos pedidos foram fechados/concluídos."
            ),
            "parameters": {
                "type": "object",
                "properties": _COMMON_FILTER_PROPERTIES,
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_average_ticket",
            "description": (
                "Calcula o ticket médio (receita total / pedidos concluídos) em R$. "
                "Use para perguntas sobre valor médio por pedido."
            ),
            "parameters": {
                "type": "object",
                "properties": _COMMON_FILTER_PROPERTIES,
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_unique_customers",
            "description": (
                "Conta o número de clientes únicos que fizeram pedidos concluídos. "
                "Use para perguntas sobre quantos clientes compraram."
            ),
            "parameters": {
                "type": "object",
                "properties": _COMMON_FILTER_PROPERTIES,
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_average_revenue_per_customer",
            "description": (
                "Calcula a receita média por cliente único (LTV simples: receita total / clientes únicos) "
                "em pedidos concluídos. Use para perguntas sobre quanto cada cliente gasta em média."
            ),
            "parameters": {
                "type": "object",
                "properties": _COMMON_FILTER_PROPERTIES,
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_cancellation_rate",
            "description": (
                "Calcula a taxa de cancelamento em porcentagem (%) sobre todos os pedidos no escopo. "
                "Use para perguntas sobre cancelamentos ou percentual de pedidos cancelados."
            ),
            "parameters": {
                "type": "object",
                "properties": _COMMON_FILTER_PROPERTIES,
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_monthly_revenue",
            "description": (
                "Retorna a série mensal (mês YYYY-MM, receita e pedidos concluídos). "
                "Use para perguntas sobre evolução mensal, melhor mês ou receita por mês."
            ),
            "parameters": {
                "type": "object",
                "properties": _COMMON_FILTER_PROPERTIES,
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_top_cities",
            "description": (
                "Lista o ranking das cidades que mais vendem por receita em pedidos concluídos. "
                "Use para perguntas sobre quais cidades mais compram ou top cidades."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "limit": {
                        "type": "integer",
                        "description": "Quantidade máxima de cidades no ranking (padrão: 5).",
                    },
                    **_COMMON_FILTER_PROPERTIES,
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_sales_summary_by_period",
            "description": (
                "Retorna um resumo completo (receita, pedidos, ticket médio, clientes únicos, "
                "receita média por cliente e taxa de cancelamento) para um intervalo de datas "
                "(start_date e end_date) e/ou categoria. Ideal para perguntas com período específico "
                "ou visão geral."
            ),
            "parameters": {
                "type": "object",
                "properties": _COMMON_FILTER_PROPERTIES,
                "required": [],
            },
        },
    },
]


def _execute_tool(df: pd.DataFrame, name: str, raw_arguments: str) -> dict[str, Any]:
    """Executa a ferramenta solicitada pelo modelo usando as funções do Python."""
    try:
        args = json.loads(raw_arguments) if raw_arguments else {}
        if not isinstance(args, dict):
            args = {}
    except json.JSONDecodeError:
        args = {}

    category = args.get("category")
    start_date = args.get("start_date")
    end_date = args.get("end_date")

    handlers: dict[str, Callable[[], Any]] = {
        "get_total_revenue": lambda: {
            "total_revenue": get_total_revenue(df, category=category, start_date=start_date, end_date=end_date),
            "currency": "BRL",
        },
        "get_total_orders": lambda: {
            "total_orders": get_total_orders(df, category=category, start_date=start_date, end_date=end_date),
        },
        "get_average_ticket": lambda: {
            "average_ticket": get_average_ticket(df, category=category, start_date=start_date, end_date=end_date),
            "currency": "BRL",
        },
        "get_unique_customers": lambda: {
            "unique_customers": get_unique_customers(df, category=category, start_date=start_date, end_date=end_date),
        },
        "get_average_revenue_per_customer": lambda: {
            "average_revenue_per_customer": get_average_revenue_per_customer(
                df, category=category, start_date=start_date, end_date=end_date
            ),
            "currency": "BRL",
        },
        "get_cancellation_rate": lambda: {
            "cancellation_rate_pct": get_cancellation_rate(
                df, category=category, start_date=start_date, end_date=end_date
            ),
        },
        "get_monthly_revenue": lambda: {
            "monthly_revenue": get_monthly_revenue(
                df, category=category, start_date=start_date, end_date=end_date
            ).to_dict(orient="records"),
            "currency": "BRL",
        },
        "get_top_cities": lambda: {
            "top_cities": get_top_cities(
                df,
                limit=int(args.get("limit", 5)),
                category=category,
                start_date=start_date,
                end_date=end_date,
            ).to_dict(orient="records"),
            "currency": "BRL",
        },
        "get_sales_summary_by_period": lambda: get_sales_summary_by_period(
            df, start_date=start_date, end_date=end_date, category=category
        ),
    }

    handler = handlers.get(name)
    if handler is None:
        return {"error": f"Ferramenta '{name}' não encontrada."}

    result = handler()
    if isinstance(result, dict):
        result.setdefault("filters_applied", {
            "category": category or "Todas",
            "start_date": start_date,
            "end_date": end_date,
            "available_categories": get_categories(df),
        })
    return result


@dataclass
class AgentResponse:
    """Resposta estruturada do agente para exibição no chat."""

    answer: str
    tools_called: list[dict[str, Any]] = field(default_factory=list)
    model_used: str = ""
    error: str | None = None


def _call_openrouter(
    messages: list[dict[str, Any]],
    api_key: str,
    model: str,
    max_retries: int = 2,
) -> dict[str, Any]:
    """Envia requisição ao endpoint OpenRouter com retry simples para limites de uso."""
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://github.com/data-pilot",
        "X-Title": "Data Pilot",
    }
    payload = {
        "model": model,
        "messages": messages,
        "tools": TOOLS_SCHEMA,
        "tool_choice": "auto",
        "temperature": 0.1,
    }

    last_error = ""
    for attempt in range(max_retries + 1):
        try:
            response = requests.post(
                OPENROUTER_CHAT_URL,
                headers=headers,
                json=payload,
                timeout=45,
            )
            if response.status_code in (429, 502, 503, 504) and attempt < max_retries:
                time.sleep(1.5 * (attempt + 1))
                continue
            response.raise_for_status()
            return response.json()
        except requests.RequestException as exc:
            last_error = str(exc)
            if attempt < max_retries:
                time.sleep(1.5 * (attempt + 1))
                continue
            raise RuntimeError(f"Falha ao consultar OpenRouter: {last_error}") from exc

    raise RuntimeError(f"Falha ao consultar OpenRouter: {last_error}")


def ask_data_pilot(
    question: str,
    df: pd.DataFrame,
    history: list[dict[str, str]] | None = None,
    max_tool_rounds: int = 5,
) -> AgentResponse:
    """Executa o loop de pergunta -> tool calling em Python -> resposta explicada pela IA."""
    load_dotenv(override=True)
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    model = os.getenv("OPENROUTER_MODEL", "openrouter/free").strip() or "openrouter/free"

    if not api_key or api_key == "sua_chave_openrouter_aqui":
        return AgentResponse(
            answer=(
                "Chave do OpenRouter não configurada. Copie `.env.example` para `.env`, "
                "adicione sua `OPENROUTER_API_KEY` e tente novamente."
            ),
            model_used=model,
            error="missing_api_key",
        )

    date_min = str(df["order_date"].min().date())
    date_max = str(df["order_date"].max().date())
    categories = ", ".join(get_categories(df))
    context_hint = (
        f"Base disponível: pedidos de {date_min} até {date_max}. "
        f"Categorias existentes: {categories}."
    )

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": f"{SYSTEM_PROMPT}\n{context_hint}"},
    ]
    if history:
        for item in history[-6:]:
            role = item.get("role")
            content = item.get("content")
            if role in ("user", "assistant") and content:
                messages.append({"role": role, "content": content})

    messages.append({"role": "user", "content": question})
    tools_called: list[dict[str, Any]] = []

    try:
        for _ in range(max_tool_rounds):
            data = _call_openrouter(messages=messages, api_key=api_key, model=model)
            choices = data.get("choices") or []
            if not choices:
                return AgentResponse(
                    answer="O modelo retornou uma resposta vazia. Tente reformular a pergunta.",
                    tools_called=tools_called,
                    model_used=data.get("model", model),
                    error="empty_choices",
                )

            assistant_msg = choices[0].get("message", {})
            tool_calls = assistant_msg.get("tool_calls") or []

            if not tool_calls:
                content = (assistant_msg.get("content") or "").strip()
                return AgentResponse(
                    answer=content or "Não recebi conteúdo explicativo do modelo.",
                    tools_called=tools_called,
                    model_used=data.get("model", model),
                )

            messages.append(
                {
                    "role": "assistant",
                    "content": assistant_msg.get("content") or "",
                    "tool_calls": tool_calls,
                }
            )

            for call in tool_calls:
                fn_info = call.get("function", {})
                fn_name = fn_info.get("name", "")
                fn_args = fn_info.get("arguments", "{}")
                result = _execute_tool(df=df, name=fn_name, raw_arguments=fn_args)
                tools_called.append(
                    {
                        "name": fn_name,
                        "arguments": fn_args,
                        "result": result,
                    }
                )
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.get("id", fn_name),
                        "name": fn_name,
                        "content": json.dumps(result, ensure_ascii=False),
                    }
                )

        return AgentResponse(
            answer="Limite de chamadas de ferramentas atingido sem resposta final. Tente perguntar de forma mais direta.",
            tools_called=tools_called,
            model_used=model,
            error="max_tool_rounds",
        )
    except Exception as exc:
        return AgentResponse(
            answer=(
                "Não foi possível obter resposta do modelo gratuito no OpenRouter agora "
                f"(eles têm limite de uso e oscilação de disponibilidade). Detalhe: {exc}"
            ),
            tools_called=tools_called,
            model_used=model,
            error="api_error",
        )
