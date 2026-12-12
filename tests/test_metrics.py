"""Testes automatizados para as camadas de preparação e métricas do Data Pilot."""

from __future__ import annotations

import unittest

try:
    import pandas as pd  # noqa: F401
    HAS_PANDAS = True
except ImportError:
    HAS_PANDAS = False


@unittest.skipUnless(HAS_PANDAS, "pandas não instalado neste ambiente")
class TestDataPilotMetrics(unittest.TestCase):
    """Garante que limpeza, métricas do painel e ferramentas retornam os mesmos números."""

    @classmethod
    def setUpClass(cls) -> None:
        from src.data_prep import load_clean_sales

        cls.df = load_clean_sales()

    def test_clean_dataset_has_expected_columns_and_no_duplicates(self) -> None:
        expected = {
            "order_id",
            "order_date",
            "customer_id",
            "city",
            "category",
            "product",
            "quantity",
            "unit_price",
            "status",
            "revenue",
        }
        self.assertTrue(expected.issubset(set(self.df.columns)))
        self.assertEqual(len(self.df), 36)
        self.assertEqual(self.df.duplicated().sum(), 0)
        self.assertTrue(set(self.df["status"].unique()).issubset({"concluido", "cancelado", "pendente"}))

    def test_core_metrics_consistency(self) -> None:
        from src.metrics import (
            get_average_revenue_per_customer,
            get_average_ticket,
            get_cancellation_rate,
            get_sales_summary_by_period,
            get_total_orders,
            get_total_revenue,
            get_unique_customers,
        )

        summary = get_sales_summary_by_period(self.df)
        self.assertEqual(summary["total_revenue"], get_total_revenue(self.df))
        self.assertEqual(summary["total_orders"], get_total_orders(self.df))
        self.assertEqual(summary["average_ticket"], get_average_ticket(self.df))
        self.assertEqual(summary["unique_customers"], get_unique_customers(self.df))
        self.assertEqual(
            summary["average_revenue_per_customer"],
            get_average_revenue_per_customer(self.df),
        )
        self.assertEqual(summary["cancellation_rate_pct"], get_cancellation_rate(self.df))

    def test_top_cities_limit_and_period_filter(self) -> None:
        from src.metrics import get_top_cities, get_total_orders

        top5 = get_top_cities(self.df, limit=5)
        self.assertLessEqual(len(top5), 5)
        self.assertTrue(top5["revenue"].is_monotonic_decreasing)

        orders_mar_may = get_total_orders(self.df, start_date="2026-03-01", end_date="2026-05-31")
        self.assertGreater(orders_mar_may, 0)
        self.assertLess(orders_mar_may, get_total_orders(self.df))


if __name__ == "__main__":
    unittest.main()
