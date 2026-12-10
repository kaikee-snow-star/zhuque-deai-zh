#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Show baseline -> latest score changes from the local run log.

Usage:
  python scripts/run_summary.py                 # all cases, default runs/
  python scripts/run_summary.py --case 05-argument
  python scripts/run_summary.py --record-dir runs --verbose

Reads runs/index.jsonl written by zhuque_check.py. One block per case,
oldest run first, so 原始分 (baseline) and 最新分 (latest) are obvious.
"""
import argparse
import json
import sys
from pathlib import Path


def load_rows(index):
    rows = []
    try:
        with index.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
    except FileNotFoundError:
        raise SystemExit("no run log at %s - run zhuque_check.py first" % index)
    return rows


def fmt(v):
    try:
        return "%.4f" % float(v)
    except (TypeError, ValueError):
        return "-"


def pass_text(row):
    """Return the delivery-line status, including rows written before `passed` existed."""
    if "passed" in row:
        return "过线" if row["passed"] else "未过线"
    if "threshold" in row:
        try:
            passed = float(row["max_conf"]) <= float(row["threshold"])
        except (TypeError, ValueError, KeyError):
            return "-"
        return "过线" if passed else "未过线"
    return "-"


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    ap = argparse.ArgumentParser(description="Summarize local zhuque runs")
    ap.add_argument("--record-dir", default="runs", help="run log directory (default: runs)")
    ap.add_argument("--case", help="only show one case")
    ap.add_argument("--verbose", action="store_true", help="print every run, not just first/last")
    args = ap.parse_args()

    rows = load_rows(Path(args.record_dir) / "index.jsonl")
    if args.case:
        rows = [r for r in rows if r.get("case") == args.case]
    if not rows:
        raise SystemExit("no matching runs")

    cases = {}
    for r in rows:
        cases.setdefault(r.get("case", "?"), []).append(r)

    for case, runs in cases.items():
        runs.sort(key=lambda r: r.get("time", ""))
        print("== %s ==" % case)
        if args.verbose or len(runs) == 1:
            shown = runs
        else:
            shown = [runs[0], runs[-1]]
        for r in shown:
            print("  %-19s %-8s max %s  mean %s  %s字/%s汉字  %s" % (
                r.get("time", "?"), r.get("stage", "?"),
                fmt(r.get("max_conf")), fmt(r.get("mean_conf")),
                r.get("chars", "?"), r.get("hanzi", "?"),
                pass_text(r)))
        if len(runs) > 1:
            print("  %-19s %-8s max %s  (原始 -> 最新)" % (
                "", "delta",
                fmt(float(runs[-1].get("max_conf", 0)) - float(runs[0].get("max_conf", 0)))))
        print()


if __name__ == "__main__":
    main()
