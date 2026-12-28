"""Unit tests for snapshot generation; run with: python -m unittest discover -s tests"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.snapshot import TIER_RE, build_snapshot, parse_base_rates  # noqa: E402


class SnapshotTests(unittest.TestCase):
    def test_simple_standard_tier(self) -> None:
        rates = parse_base_rates('tier("standard", p * 2 + cr * 0.1 + cc * 2.5 + c * 10)')
        self.assertEqual(rates["rate_tier"], "standard")
        self.assertEqual(rates["base_input_per_million"], 2.0)
        self.assertEqual(rates["base_output_per_million"], 10.0)

    def test_context_branch_uses_first_tier(self) -> None:
        expr = (
            'len <= 272000 ? tier("0_272k", p * 8 + cr * 0.4 + cc * 10 + '
            'cc12h * 20 + ai * 8 + c * 40) : tier("272k_plus", p * 16 + c * 60)'
        )
        rates = parse_base_rates(expr)
        self.assertEqual(rates["rate_tier"], "0_272k")
        self.assertEqual(rates["base_input_per_million"], 8.0)
        self.assertEqual(rates["base_output_per_million"], 40.0)

    def test_off_peak_tier(self) -> None:
        rates = parse_base_rates('tier("off_peak", p * 0.15 + cr * 0.003 + c * 0.6)')
        self.assertEqual(rates["base_input_per_million"], 0.15)
        self.assertEqual(rates["base_output_per_million"], 0.6)

    def test_missing_expression(self) -> None:
        rates = parse_base_rates(None)
        self.assertIsNone(rates["base_input_per_million"])
        self.assertIsNone(rates["base_output_per_million"])

    def test_snapshot_shapes(self) -> None:
        raw = {
            "data": [
                {
                    "model_name": "alpha",
                    "vendor_id": 1,
                    "enable_groups": ["g1"],
                    "supported_endpoint_types": ["openai"],
                    "billing_mode": "tiered_expr",
                    "billing_expr": 'tier("standard", p * 1 + c * 2)',
                }
            ],
            "vendors": [{"id": 1, "name": "Acme"}],
            "supported_endpoint": {"openai": {}},
            "model_order": {"tokens": ["alpha"]},
        }
        snapshot = build_snapshot(raw, fetched_at="2026-01-01T00:00:00Z")
        self.assertEqual(snapshot["stats"]["models"], 1)
        self.assertEqual(snapshot["stats"]["vendors"], 1)
        self.assertEqual(snapshot["models"][0]["vendor"], "Acme")
        self.assertEqual(snapshot["models"][0]["base_output_per_million"], 2.0)


if __name__ == "__main__":
    unittest.main()
