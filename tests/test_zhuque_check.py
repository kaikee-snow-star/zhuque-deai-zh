#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Unit tests for scripts/zhuque_check.py. No API calls, no network."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import zhuque_check as zc  # noqa: E402


class RingTextTest(unittest.TestCase):
    def test_semantic_order(self):
        text = zc.ring_text({"1": 0.5, "0": 0.25, "2": 0.25})
        self.assertEqual(text, "人工 25.0%  疑似AI 25.0%  AI特征 50.0%")

    def test_missing_key_is_skipped(self):
        self.assertEqual(zc.ring_text({"0": 1}), "人工 100.0%")


class ResolveThresholdTest(unittest.TestCase):
    def test_default_is_delivery_line(self):
        self.assertEqual(zc.resolve_threshold(None, {}), 0.7)

    def test_config_value(self):
        self.assertEqual(zc.resolve_threshold(None, {"threshold": 0.5}), 0.5)

    def test_cli_wins_over_config(self):
        self.assertEqual(zc.resolve_threshold(0.6, {"threshold": 0.5}), 0.6)

    def test_out_of_range_rejected(self):
        for value in (0, 1, 1.5, -0.1):
            with self.assertRaises(SystemExit):
                zc.resolve_threshold(value, {})

    def test_non_numeric_rejected(self):
        with self.assertRaises(SystemExit):
            zc.resolve_threshold(None, {"threshold": "abc"})


class LoadConfigTest(unittest.TestCase):
    @staticmethod
    def _write(path, payload):
        path.write_text(json.dumps(payload), encoding="utf-8")

    def _load_with(self, paths):
        old = zc.CONFIG_PATHS
        zc.CONFIG_PATHS = paths
        try:
            return zc.load_config()
        finally:
            zc.CONFIG_PATHS = old

    def test_earlier_file_wins_and_empty_value_does_not_mask(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = Path(tmp) / "first.json"
            second = Path(tmp) / "second.json"
            self._write(first, {"threshold": 0.5, "api_key": ""})
            self._write(second, {"api_key": "from-second", "threshold": 0.9})
            config = self._load_with([first, second])
            self.assertEqual(config["threshold"], 0.5)
            self.assertEqual(config["api_key"], "from-second")

    def test_missing_files_are_ignored(self):
        config = self._load_with([Path("no-such-a.json"), Path("no-such-b.json")])
        self.assertEqual(config, {})

    def test_malformed_json_exits(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.json"
            bad.write_text("{not json", encoding="utf-8")
            with self.assertRaises(SystemExit):
                self._load_with([bad])


class RecordRunTest(unittest.TestCase):
    def test_index_carries_threshold_and_passed(self):
        with tempfile.TemporaryDirectory() as tmp:
            seg = {"order": 1, "conf": 0.42, "label": 0, "text": "x", "position": [0, 1]}
            run_dir = zc.record_run(
                tmp, "case", "stage", "src", "x",
                {"segment_labels": []}, [seg], {"0": 1}, seg, 0.42, 0.42, 0.7)
            row = json.loads((Path(tmp) / "index.jsonl").read_text(encoding="utf-8").strip())
            self.assertEqual(row["threshold"], 0.7)
            self.assertTrue(row["passed"])
            self.assertTrue((run_dir / "summary.md").exists())

    def test_failed_run_is_marked(self):
        with tempfile.TemporaryDirectory() as tmp:
            seg = {"order": 1, "conf": 0.91, "label": 1, "text": "x", "position": [0, 1]}
            zc.record_run(
                tmp, "case", "stage", "src", "x",
                {"segment_labels": []}, [seg], {"1": 1}, seg, 0.91, 0.91, 0.7)
            row = json.loads((Path(tmp) / "index.jsonl").read_text(encoding="utf-8").strip())
            self.assertFalse(row["passed"])


if __name__ == "__main__":
    unittest.main()
