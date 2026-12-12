"""Camada 1: Preparação e limpeza dos dados de vendas."""

from __future__ import annotations

from pathlib import Path
import unicodedata

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_SALES_PATH = BASE_DIR / "data" / "sales.csv"
CLEAN_SALES_PATH = BASE_DIR / "data" / "sales_clean.csv"

STATUS_MAP = {
    "concluido": "concluido",
    "cancelado": "cancelado",
    "pendente": "pendente",
}


def _normalize_text(value: object) -> str:
    """Remove espaços extras, acentos e converte texto para minúsculas."""
    text = str(value).strip().lower()
    normalized = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in normalized if not unicodedata.combining(ch))


def _parse_mixed_dates(series: pd.Series) -> pd.Series:
    """Converte datas em formato ISO (YYYY-MM-DD) ou brasileiro (DD/MM/YYYY)."""
    iso_dates = pd.to_datetime(series, format="%Y-%m-%d", errors="coerce")
    br_dates = pd.to_datetime(series, format="%d/%m/%Y", errors="coerce")
    parsed = iso_dates.fillna(br_dates)
    if parsed.isna().any():
        fallback = pd.to_datetime(series[parsed.isna()], dayfirst=True, errors="coerce")
        parsed = parsed.fillna(fallback)
    return parsed


def prepare_sales_data(
    raw_path: Path = RAW_SALES_PATH,
    clean_path: Path = CLEAN_SALES_PATH,
) -> pd.DataFrame:
    """Lê o CSV bruto, limpa os dados e salva o arquivo tratado com ';' e ','."""
    df = pd.read_csv(raw_path, encoding="utf-8")

    # Converte datas e padroniza textos/status
    df["order_date"] = _parse_mixed_dates(df["order_date"])
    df["status"] = df["status"].map(_normalize_text).map(
        lambda val: STATUS_MAP.get(val, val)
    )
    for col in ("customer_id", "city", "category", "product"):
        df[col] = df[col].astype(str).str.strip()

    # Garante tipos numéricos e remove linhas duplicadas ou inválidas
    df["order_id"] = pd.to_numeric(df["order_id"], errors="coerce").astype("Int64")
    df["quantity"] = pd.to_numeric(df["quantity"], errors="coerce").astype("Int64")
    df["unit_price"] = pd.to_numeric(df["unit_price"], errors="coerce").astype(float)
    df = df.dropna(subset=["order_id", "order_date", "quantity", "unit_price"])
    df = df.drop_duplicates().reset_index(drop=True)

    # Cria a coluna de receita do pedido
    df["revenue"] = (df["quantity"] * df["unit_price"]).round(2)

    clean_path.parent.mkdir(parents=True, exist_ok=True)
    df_to_save = df.copy()
    df_to_save["order_date"] = df_to_save["order_date"].dt.strftime("%Y-%m-%d")
    df_to_save.to_csv(
        clean_path,
        sep=";",
        decimal=",",
        index=False,
        encoding="utf-8",
    )
    return df


def load_clean_sales(
    clean_path: Path = CLEAN_SALES_PATH,
    raw_path: Path = RAW_SALES_PATH,
) -> pd.DataFrame:
    """Lê o CSV limpo usando ';' como separador e ',' como decimal."""
    if not clean_path.exists():
        prepare_sales_data(raw_path=raw_path, clean_path=clean_path)

    df = pd.read_csv(
        clean_path,
        sep=";",
        decimal=",",
        parse_dates=["order_date"],
        encoding="utf-8",
    )
    return df


if __name__ == "__main__":
    cleaned = prepare_sales_data()
    print(f"Arquivo limpo salvo em: {CLEAN_SALES_PATH} ({len(cleaned)} registros)")
