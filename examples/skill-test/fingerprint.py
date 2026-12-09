#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Four fingerprint metrics from zhuque-deai-zh/SKILL.md.

No API key needed. This only measures the four local proxies; it is not the
Zhuque AIGC score.
"""
import re
import statistics
import sys
from pathlib import Path

HANZI = re.compile(r"[一-鿿]")
NUM = re.compile(r"\d+(?:\.\d+)?")
SENT = re.compile(r"[。！？]+")


def hanzi(s):
    return len(HANZI.findall(s))


def metrics(text):
    h = hanzi(text)
    nums = NUM.findall(text)
    sents = [p.strip() for p in SENT.split(text) if p.strip()]
    lens = [hanzi(p) for p in sents]
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    plens = [hanzi(p) for p in paras]
    return {
        "hanzi": h,
        "density": (len(nums) / h * 100) if h else 0.0,
        "sent_std": statistics.pstdev(lens) if len(lens) > 1 else 0.0,
        "first": text.count("我"),
        "para_range": (max(plens) - min(plens)) if len(plens) > 1 else 0,
        "paras": len(paras),
        "sents": len(sents),
    }


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    paths = [Path(p) for p in sys.argv[1:]]
    if not paths:
        raise SystemExit("usage: python fingerprint.py <file> [file ...]")

    print("%-28s %6s %10s %8s %8s %10s %6s"
          % ("file", "hanzi", "num/100", "sent_sd", "first", "para_rng", "paras"))
    for p in paths:
        m = metrics(p.read_text(encoding="utf-8"))
        print("%-28s %6d %10.2f %8.2f %8d %10d %6d"
              % (p.name, m["hanzi"], m["density"], m["sent_std"],
                 m["first"], m["para_range"], m["paras"]))
    print("\n阈值参考：数字密度 过检≈1.8 / 高危≥5；句长σ 过检≥12 / 数据稿≤8；"
          "第一人称 过检≈10 / 数据稿≤4；段长极差 越大越好。")


if __name__ == "__main__":
    main()
