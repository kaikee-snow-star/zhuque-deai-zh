#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zhuque AIGC detection client for the zhuque-deai-zh skill.

Usage:
  export ZHUQUE_API_KEY=<key>          # macOS / Linux / Git Bash
  set ZHUQUE_API_KEY=<key>             # Windows cmd
  python scripts/zhuque_check.py article.md
  python scripts/zhuque_check.py --text "直接粘贴的文本"
  python scripts/zhuque_check.py article.md --no-merge   # per-block diagnosis
  python scripts/zhuque_check.py article.md --json       # raw response
  python scripts/zhuque_check.py article.md --threshold 0.5   # strict human line

Key lookup order:
  1. ZHUQUE_API_KEY environment variable
  2. <skill>/config.local.json  {"api_key": "..."}
  3. ~/.zhuque-deai-zh/config.json

Delivery line (threshold):
  default 0.7 (the skill's delivery line). Override with --threshold,
  or "threshold" in the same config file. <0.5 is the human band;
  0.5-0.7 passes delivery but is still labeled "suspected AI".

Every run is recorded under runs/ by default (text.md, response.json,
summary.md, and index.jsonl). Use --no-record to disable.

Field meanings (verified against the web report):
  segment_labels[].conf   -> fragment AIGC value (0-1), same scale as the web report
  label                   -> 0 = human, 2 = suspected AI, 1 = AI feature
  labels_ratio            -> share of CHARACTERS per class (the ring)
  position                -> [start, length], NOT [start, end]
  softmax_confidence      -> whole-document confidence, NOT the score to optimize
"""
import argparse
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

try:
    import requests
except ImportError:
    raise SystemExit("requests is required: pip install requests")

DEFAULT_ENDPOINT = "https://ai-gateway.edgeone.link/v1/providers/zhuque-text/classify"
OFFICIAL_PREFIX = "https://ai-gateway.edgeone.link/"
LABELS = {0: "人工", 2: "疑似AI", 1: "AI特征"}
CONFIG_PATHS = [
    Path(__file__).resolve().parent.parent / "config.local.json",
    Path.home() / ".zhuque-deai-zh" / "config.json",
]
DEFAULT_THRESHOLD = 0.7


def hanzi_count(s):
    return len(re.findall(r"[一-鿿]", s))


def ring_text(ratio):
    """Render labels_ratio in semantic order: human, suspected, AI feature."""
    order = [0, 2, 1]
    parts = []
    for key in order:
        value = ratio.get(str(key), ratio.get(key))
        if value is not None:
            parts.append("%s %.1f%%" % (LABELS[key], float(value) * 100))
    for key, value in sorted(ratio.items(), key=lambda kv: str(kv[0])):
        if str(key) in ("0", "1", "2"):
            continue
        parts.append("%s %.1f%%" % (LABELS.get(key, key), float(value) * 100))
    return "  ".join(parts)


def load_config():
    """Merge config files, earlier paths win per key.

    Merging (instead of returning the first file) keeps a key from a later
    file usable when an earlier file only sets other keys, e.g. a local
    config that sets threshold but relies on ~/.zhuque-deai-zh for the key.
    """
    merged = {}
    for path in CONFIG_PATHS:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            continue
        except (OSError, ValueError) as exc:
            raise SystemExit("failed to read %s: %s" % (path, exc))
        if not isinstance(data, dict):
            raise SystemExit("%s must contain a JSON object" % path)
        for key, value in data.items():
            if isinstance(value, str) and not value.strip():
                continue  # an empty value must not mask a later file's value
            merged.setdefault(key, value)
    return merged


def load_key(config):
    key = (os.environ.get("ZHUQUE_API_KEY") or "").strip()
    if key:
        return key
    key = (config.get("api_key") or "").strip()
    if key:
        return key
    raise SystemExit(
        "ZHUQUE_API_KEY is not set and no local config found. "
        "Set the env var or create config.local.json with {\"api_key\": \"...\"}"
    )


def resolve_threshold(cli_value, config):
    value = cli_value
    if value is None:
        value = config.get("threshold", DEFAULT_THRESHOLD)
    try:
        value = float(value)
    except (TypeError, ValueError):
        raise SystemExit("threshold must be a number between 0 and 1")
    if not 0 < value < 1:
        raise SystemExit("threshold must be between 0 and 1 (got %s)" % value)
    return value


def safe_name(s):
    return re.sub(r"[^0-9A-Za-z_.-]+", "-", s).strip("-") or "run"


def record_run(record_dir, case, stage, source, text, data,
               segs, ratio, worst, max_conf, mean_conf, threshold):
    now = datetime.now()
    run_dir = Path(record_dir) / ("%s_%s_%s" % (
        now.strftime("%Y%m%d-%H%M%S-%f"), safe_name(case), safe_name(stage)))
    run_dir.mkdir(parents=True, exist_ok=True)

    (run_dir / "text.md").write_text(text, encoding="utf-8")
    (run_dir / "response.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# Run: %s / %s" % (case, stage),
        "",
        "- time: %s" % now.isoformat(timespec="seconds"),
        "- source: %s" % source,
        "- chars: %d | hanzi: %d | segments: %d"
        % (len(text), hanzi_count(text), len(segs)),
        "- max_conf: %.4f" % max_conf,
        "- mean_conf: %.4f" % mean_conf,
        "- threshold: %.2f (%s)" % (
            threshold, "通过" if max_conf <= threshold else "未达交付线"),
        "- labels_ratio: %s" % ring_text(ratio),
    ]
    if worst:
        lines.append("- worst: #%s AIGC %.4f [%s]" % (
            worst.get("order"), float(worst.get("conf", 0)),
            LABELS.get(worst.get("label"), worst.get("label"))))
    lines += ["", "## Segments", ""]
    for idx, seg in enumerate(segs, 1):
        conf = float(seg.get("conf", 0))
        label = LABELS.get(seg.get("label"), seg.get("label"))
        order = seg.get("order") or idx
        pos = seg.get("position") or [0, 0]
        if not isinstance(pos, (list, tuple)) or len(pos) != 2:
            pos = [0, 0]
        start, length = pos
        raw_body = seg.get("text", "") or ""
        body = raw_body.replace("\n", " / ")
        lines.append("- #%s  AIGC %.4f  %s  %d字符/%d汉字  pos [%d, %d)  %s" % (
            order, conf, label, len(raw_body), hanzi_count(raw_body),
            start, start + length, body[:80]))
    (run_dir / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    index = Path(record_dir) / "index.jsonl"
    row = {
        "time": now.isoformat(timespec="seconds"),
        "case": case,
        "stage": stage,
        "source": source,
        "chars": len(text),
        "hanzi": hanzi_count(text),
        "max_conf": round(max_conf, 4),
        "mean_conf": round(mean_conf, 4),
        "threshold": round(threshold, 2),
        "passed": max_conf <= threshold,
        "labels_ratio": ratio,
        "run_dir": str(run_dir),
    }
    with index.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return run_dir


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    ap = argparse.ArgumentParser(description="Zhuque AIGC check via gateway API")
    ap.add_argument("path", nargs="?", help="UTF-8 text file to check (omit when using --text)")
    ap.add_argument("-t", "--text", help="inline text to check instead of a file")
    ap.add_argument("--no-merge", action="store_true",
                    help="per-block slicing; useful for locating the worst block")
    ap.add_argument("--json", action="store_true", help="dump raw JSON response")
    ap.add_argument("--endpoint", default=DEFAULT_ENDPOINT,
                    help="API endpoint; defaults to the official EdgeOne gateway")
    ap.add_argument("--allow-endpoint", action="store_true",
                    help="allow sending the API key to a non-official endpoint (dangerous)")
    ap.add_argument("--timeout", type=int, default=60)
    ap.add_argument("--threshold", type=float, default=None,
                    help="delivery line for max segment conf (default: config, else 0.7)")
    ap.add_argument("--case", help="case label for the run log (default: file stem or inline)")
    ap.add_argument("--stage", default="check",
                    help="stage label, e.g. baseline / round1 / round2")
    ap.add_argument("--record-dir", default="runs",
                    help="local run log directory (default: runs)")
    ap.add_argument("--no-record", action="store_true", help="do not write the local run log")
    args = ap.parse_args()

    if args.path is None and args.text is None:
        raise SystemExit("provide input: a file path or --text")
    if args.path is not None and args.text is not None:
        raise SystemExit("provide only one input: a file path or --text")

    config = load_config()
    key = load_key(config)
    threshold = resolve_threshold(args.threshold, config)

    if not args.endpoint.startswith(OFFICIAL_PREFIX) and not args.allow_endpoint:
        raise SystemExit(
            "refusing to send ZHUQUE_API_KEY to a non-official endpoint:\n  %s\n"
            "use --allow-endpoint only if you trust that endpoint." % args.endpoint
        )

    if args.text is not None:
        text = args.text
        source = "<inline text>"
    else:
        with open(args.path, "r", encoding="utf-8") as f:
            text = f.read()
        source = args.path
    text = text.rstrip("\n")
    if not text.strip():
        raise SystemExit("empty input")

    try:
        resp = requests.post(
            args.endpoint,
            headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
            json={"text": text, "is_merge": not args.no_merge},
            timeout=args.timeout,
        )
    except requests.RequestException as exc:
        raise SystemExit("request failed: %s" % exc)

    if resp.status_code != 200:
        print("HTTP %s" % resp.status_code, file=sys.stderr)
        print(resp.text[:1000], file=sys.stderr)
        if resp.status_code in (401, 403):
            print("check ZHUQUE_API_KEY", file=sys.stderr)
        raise SystemExit(1)

    try:
        data = resp.json()
    except ValueError:
        print("response is not JSON:", file=sys.stderr)
        print(resp.text[:1000], file=sys.stderr)
        raise SystemExit(1)

    segs = data.get("segment_labels") or []
    if not segs:
        print("response has no segment_labels; refusing to report a pass:",
              file=sys.stderr)
        print(json.dumps(data, ensure_ascii=False)[:1000], file=sys.stderr)
        raise SystemExit(1)
    ratio = data.get("labels_ratio") or {}
    worst = max(segs, key=lambda s: float(s.get("conf", 0)), default=None)
    confs = [float(s.get("conf", 0)) for s in segs]
    max_conf = max(confs) if confs else 0.0
    mean_conf = (sum(confs) / len(confs)) if confs else 0.0
    case = args.case or (Path(args.path).stem if args.path else "inline")

    if not args.no_record:
        run_dir = record_run(args.record_dir, case, args.stage, source, text,
                             data, segs, ratio, worst, max_conf, mean_conf,
                             threshold)
        print("record  : %s" % run_dir, file=sys.stderr if args.json else sys.stdout)

    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return

    share = ring_text(ratio)

    print("source  : %s" % source)
    print("chars   : %d | hanzi: %d | segments: %d" % (len(text), hanzi_count(text), len(segs)))
    print("ring    : %s" % share)
    print("max/mean: %.4f / %.4f" % (max_conf, mean_conf))
    if worst:
        print("worst   : #%s  AIGC %.4f  [%s]"
              % (worst.get("order"), float(worst.get("conf", 0)),
                 LABELS.get(worst.get("label"), worst.get("label"))))
    print("line    : %.2f  ->  %s"
          % (threshold, "通过" if max_conf <= threshold else "未达交付线"))
    print()

    for idx, seg in enumerate(segs, 1):
        conf = float(seg.get("conf", 0))
        label = LABELS.get(seg.get("label"), seg.get("label"))
        order = seg.get("order") or idx
        pos = seg.get("position") or [0, 0]
        if not isinstance(pos, (list, tuple)) or len(pos) != 2:
            pos = [0, 0]
        start, length = pos
        body = seg.get("text", "")
        print("#%-2s  AIGC %.4f  %-4s  %d字符/%d汉字  pos [%d, %d)  %s"
              % (order, conf, label, len(body), hanzi_count(body),
                 start, start + length,
                 "  <-- 超过 %.2f" % threshold if conf > threshold else ""))
        print("     " + body[:48].replace("\n", " / "))
    print()
    print("note: position is [start, length]; segment conf is the score; "
          "softmax_confidence is not.")


if __name__ == "__main__":
    main()
