"""Ragas 评测第 3 步：从 dataset_raw.jsonl 里挑出 60 道题（每产品 5 道）。

用法（在 agent-service 目录）：
    PYTHONPATH=. .venv/Scripts/python.exe eval/pick_questions.py --per-product 5

选择规则：每个产品先各桶取一条（core / claim / exclusion / other / glossary），
桶不够时按 question_type 多样性补齐，最后按顺序补满配额。
输出：eval/dataset.jsonl（60 行）
"""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
BUCKET_ORDER = ["core", "claim", "exclusion", "other", "glossary"]


def pick_for_product(rows: list[dict], quota: int) -> list[dict]:
    """贪心：优先补未覆盖的桶，其次补未覆盖的题型，最后按原顺序补满。"""
    chosen: list[dict] = []
    used: set[str] = set()
    types = Counter()

    def take(row: dict) -> None:
        chosen.append(row)
        used.add(row["id"])
        types[row["question_type"]] += 1

    # 1) 每个桶各拿一条，保持题目覆盖保障内容/理赔/免责等不同章节
    for bucket in BUCKET_ORDER:
        if len(chosen) >= quota:
            break
        for row in rows:
            if row["id"] not in used and row["bucket"] == bucket:
                take(row)
                break

    # 2) 补齐：优先题型最少的那种题
    while len(chosen) < quota:
        remaining = [r for r in rows if r["id"] not in used]
        if not remaining:
            break
        remaining.sort(key=lambda r: (types[r["question_type"]], r["id"]))
        take(remaining[0])
    return chosen


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--per-product", type=int, default=5)
    parser.add_argument("--in", dest="infile", default=str(EVAL_DIR / "dataset_raw.jsonl"))
    parser.add_argument("--out", default=str(EVAL_DIR / "dataset.jsonl"))
    args = parser.parse_args()

    rows = [
        json.loads(line)
        for line in Path(args.infile).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    by_product: dict[int, list[dict]] = defaultdict(list)
    for r in rows:
        by_product[r["product_id"]].append(r)

    picked: list[dict] = []
    for product_id in sorted(by_product):
        picked.extend(pick_for_product(by_product[product_id], args.per_product))

    out = Path(args.out)
    with out.open("w", encoding="utf-8") as f:
        for r in picked:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"picked={len(picked)} -> {out}")
    print("per product:", dict(sorted(Counter(r["product_id"] for r in picked).items())))
    print("per bucket:", dict(Counter(r["bucket"] for r in picked)))
    print("per type:", dict(Counter(r["question_type"] for r in picked)))


if __name__ == "__main__":
    main()
