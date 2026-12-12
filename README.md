# Data Pilot

Painel de vendas em Python (Streamlit + Plotly) com assistente conversacional em português conectado ao OpenRouter via **chamada de ferramentas (tool calling)**, sem frameworks de agentes.

**Regra central:** *o Python calcula, a IA só explica.* Todos os números exibidos no chat vêm das mesmas funções Python que alimentam o painel, evitando alucinações ou estimativas inventadas pelo modelo de linguagem.

---

## O que o Data Pilot faz e de onde vêm os dados

- **Origem dos dados:** A base bruta fica em `data/sales.csv`, simulando pedidos de uma loja de tecnologia e escritório (janeiro a junho de 2026), com colunas de pedido, data (em formatos mistos `YYYY-MM-DD` e `DD/MM/YYYY`), cliente, cidade, categoria, produto, quantidade, preço unitário e status (`Concluído`, `Cancelado`, `Pendente`), além de registros duplicados propositais para validar a etapa de limpeza.
- **Camada 1 — Preparação (`src/data_prep.py`):** Lê `data/sales.csv` com `pandas`, padroniza datas e `status` (sem acentos e em minúsculas), remove duplicados, calcula a coluna `revenue` (`quantity * unit_price`) e salva `data/sales_clean.csv` usando `;` como separador e `,` como decimal.
- **Camada 2 — Métricas (`src/metrics.py`):** Funções puras em Python para calcular receita total, pedidos concluídos, ticket médio, clientes únicos, taxa de cancelamento, receita média por cliente, receita mensal, ranking de cidades e resumo por período.
- **Camada 3 — Painel (`src/charts.py` e `app.py`):** Interface Streamlit com dois menus na barra lateral:
  - **Painel de Vendas:** Cards de KPIs, filtro por categoria, gráfico de receita mensal (Plotly) e gráfico das 5 cidades que mais vendem.
  - **Conversa com os Dados:** Chat em português onde o modelo escolhe sozinho qual ferramenta Python chamar e explica a resposta com base no retorno exato da função.
- **Camada 4 — Agente (`src/agent.py`):** Integração direta com a API do OpenRouter (`openrouter/free`) via requisições HTTP (`requests`), enviando as definições das ferramentas (`TOOLS_SCHEMA`) e executando localmente a ferramenta solicitada pelo modelo.

---

## Estrutura do projeto

```text
data-pilot/
├── .env.example
├── .gitignore
├── README.md
├── requirements.txt
├── app.py
├── data/
│   ├── sales.csv
│   └── sales_clean.csv
├── src/
│   ├── __init__.py
│   ├── agent.py
│   ├── charts.py
│   ├── data_prep.py
│   └── metrics.py
└── tests/
    └── test_metrics.py
```

---

## Como instalar, configurar o `.env` e rodar o app

### 1. Criar ambiente virtual e instalar dependências

```bash
python3 -m venv .venv
source .venv/bin/activate  # No Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configurar variáveis de ambiente (OpenRouter)

Crie uma conta em [openrouter.ai](https://openrouter.ai/), gere uma chave de API e copie o arquivo de exemplo:

```bash
cp .env.example .env
```

Edite o `.env` com a sua chave:

```env
OPENROUTER_API_KEY=sk-or-v1-sua-chave-aqui
OPENROUTER_MODEL=openrouter/free
```

> **Observação:** Nunca versione o arquivo `.env`. Ele já está listado no `.gitignore` para garantir que apenas `.env.example` vá para o GitHub. Modelos gratuitos como `openrouter/free` têm limite de requisições e oscilação de velocidade; se trocar de modelo no `.env`, confirme no OpenRouter se o modelo escolhido suporta *tool calling*.

### 3. (Opcional) Reexecutar a limpeza dos dados

O arquivo `data/sales_clean.csv` já está gerado, mas você pode recriá-lo a qualquer momento:

```bash
python -m src.data_prep
```

### 4. Rodar a aplicação Streamlit

Rode sempre com `streamlit run` (e não como script Python comum):

```bash
streamlit run app.py
```

### 5. Rodar os testes

```bash
python -m unittest discover -s tests -v
```

---

## Ferramentas que o modelo pode chamar

Todas as ferramentas abaixo estão declaradas em `TOOLS_SCHEMA` (`src/agent.py`) e executam diretamente as funções de `src/metrics.py` (sempre sobre pedidos concluídos, exceto a taxa de cancelamento):

| Ferramenta | O que calcula | Parâmetros opcionais |
|---|---|---|
| `get_total_revenue` | Receita total (R$) | `category`, `start_date`, `end_date` |
| `get_total_orders` | Total de pedidos concluídos | `category`, `start_date`, `end_date` |
| `get_average_ticket` | Ticket médio (`receita / pedidos`) | `category`, `start_date`, `end_date` |
| `get_unique_customers` | Clientes únicos com pedidos concluídos | `category`, `start_date`, `end_date` |
| `get_average_revenue_per_customer` | Receita média por cliente único | `category`, `start_date`, `end_date` |
| `get_cancellation_rate` | Taxa de cancelamento (%) | `category`, `start_date`, `end_date` |
| `get_monthly_revenue` | Receita e pedidos mês a mês (`YYYY-MM`) | `category`, `start_date`, `end_date` |
| `get_top_cities` | Ranking das cidades com maior receita | `limit`, `category`, `start_date`, `end_date` |
| `get_sales_summary_by_period` | Resumo consolidado de todas as métricas | `start_date`, `end_date`, `category` |

---

## Melhorias implementadas sobre a base do desafio

1. **Nova métrica — Receita média por cliente (`get_average_revenue_per_customer`):** Card no painel e ferramenta dedicada no chat para responder quanto cada cliente único gasta em média.
2. **Novo gráfico — Top 5 cidades que mais vendem (`build_top_cities_chart` + `get_top_cities`):** Gráfico de barras horizontais no Plotly dentro do painel e ferramenta consultável pelo chat.
3. **Nova intenção com parâmetros de período (`get_sales_summary_by_period`):** Permite perguntas com intervalo de datas (ex.: *"Como foram as vendas entre 2026-03-01 e 2026-05-31?"*) com os mesmos cálculos do painel.
4. **Transparência no chat:** Cada resposta exibe um painel expansível com o nome exato da ferramenta Python chamada, os argumentos usados e o JSON retornado, provando que os números batem com o painel.

---

