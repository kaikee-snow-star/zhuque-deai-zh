#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zhuque AIGC detection client for the zhuque-deai-zh skill.

Usage:
  export ZHUQUE_API_KEY=<key>          # macOS / Linux / Git Bash
  set ZHUQUE_API_KEY=<key>             # Windows cmd
  python scripts/zhuque_check.py article.md
  python scripts/zhuque_check.py article.md --no-merge   # per-block diagnosis
  python scripts/zhuque_check.py article.md --json       # raw response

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

try:
    import requests
except ImportError:
    raise SystemExit("requests is required: pip install requests")

DEFAULT_ENDPOINT = "https://ai-gateway.edgeone.link/v1/providers/zhuque-text/classify"
OFFICIAL_PREFIX = "https://ai-gateway.edgeone.link/"
LABELS = {0: "人工", 2: "疑似AI", 1: "AI特征"}


def hanzi_count(s):
    return len(re.findall(r"[一-鿿]", s))


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    ap = argparse.ArgumentParser(description="Zhuque AIGC check via gateway API")
    ap.add_argument("path", help="UTF-8 text file to check")
    ap.add_argument("--no-merge", action="store_true",
                    help="per-block slicing; useful for locating the worst block")
    ap.add_argument("--json", action="store_true", help="dump raw JSON response")
    ap.add_argument("--endpoint", default=DEFAULT_ENDPOINT,
                    help="API endpoint; defaults to the official EdgeOne gateway")
    ap.add_argument("--allow-endpoint", action="store_true",
                    help="allow sending the API key to a non-official endpoint (dangerous)")
    ap.add_argument("--timeout", type=int, default=60)
    args = ap.parse_args()

    key = os.environ.get("ZHUQUE_API_KEY")
    if not key:
        raise SystemExit("ZHUQUE_API_KEY is not set (set it as an env var, do not hardcode it)")

    if not args.endpoint.startswith(OFFICIAL_PREFIX) and not args.allow_endpoint:
        raise SystemExit(
            "refusing to send ZHUQUE_API_KEY to a non-official endpoint:\n  %s\n"
            "use --allow-endpoint only if you trust that endpoint." % args.endpoint
        )

    with open(args.path, "r", encoding="utf-8") as f:
        text = f.read().rstrip("\n")
    if not text.strip():
        raise SystemExit("empty file")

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

    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return

    segs = data.get("segment_labels") or []
    ratio = data.get("labels_ratio") or {}
    share = "  ".join("%s %.1f%%" % (LABELS.get(int(k), k), float(v) * 100)
                      for k, v in sorted(ratio.items()))
    worst = max(segs, key=lambda s: float(s.get("conf", 0)), default=None)

    print("file    : %s" % args.path)
    print("chars   : %d | hanzi: %d | segments: %d" % (len(text), hanzi_count(text), len(segs)))
    print("ring    : %s" % share)
    if worst:
        print("worst   : #%s  AIGC %.4f  [%s]"
              % (worst.get("order"), float(worst.get("conf", 0)),
                 LABELS.get(worst.get("label"), worst.get("label"))))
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
                 start, start + length, "  <-- 超过 0.5" if conf >= 0.5 else ""))
        print("     " + body[:48].replace("\n", " / "))
    print()
    print("note: position is [start, length]; segment conf is the score; "
          "softmax_confidence is not.")


if __name__ == "__main__":
    main()
