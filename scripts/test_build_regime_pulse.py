"""Offline regression tests for news pulse comparisons."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import build_regime_pulse


class NewsPulseTest(unittest.TestCase):
    def run_comparison(self, current_count, prior_count):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            articles = [
                {
                    "published": published,
                    "domain": f"publisher-{i % 3}.example",
                    "topics": ["test-topic"],
                }
                for published, count in (
                    ("2026-12-15T10:00:00Z", current_count),
                    ("2026-11-28T10:00:00Z", prior_count),
                )
                for i in range(count)
            ]
            inputs = {
                "articles.json": {
                    "updatedAt": "2026-12-16T12:00:00Z",
                    "firstScanAt": "2026-11-01T00:00:00Z",
                    "articles": articles,
                },
                "scans.json": {"scans": [{} for _ in range(14)]},
                "config.json": {"topics": [{"id": "test-topic", "label": "Test topic"}]},
            }
            for name, data in inputs.items():
                (directory / name).write_text(json.dumps(data), encoding="utf-8")
            with patch.object(build_regime_pulse, "D", directory):
                with contextlib.redirect_stdout(io.StringIO()):
                    build_regime_pulse.main()
            pulse = json.loads((directory / "market-pulse.json").read_text(encoding="utf-8"))
            history = json.loads((directory / "pulse-history.json").read_text(encoding="utf-8"))
        self.assertTrue(pulse["historicalComparisonReady"])
        return pulse["topics"][0], history["snapshots"][0]["topics"][0]

    def assert_comparison(self, current, prior, coverage, delta):
        topic, history_topic = self.run_comparison(current, prior)
        self.assertIs(topic["coverageSufficient"], coverage)
        self.assertEqual(topic["attentionDeltaPct"], delta)
        self.assertEqual(history_topic["attentionDeltaPct"], delta)

    def test_empty_prior_period(self):
        self.assert_comparison(current=9, prior=0, coverage=True, delta=None)

    def test_empty_current_period(self):
        self.assert_comparison(current=0, prior=9, coverage=False, delta=None)

    def test_two_covered_periods(self):
        self.assert_comparison(current=12, prior=9, coverage=True, delta=33.3)


if __name__ == "__main__":
    unittest.main()
