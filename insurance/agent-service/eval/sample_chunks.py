"""Ragas 评测数据集第 1 步：从当前生效的父块里分层抽样候选源块。

用法（在 agent-service 目录）：
    PYTHONPATH=. .venv/Scripts/python.exe eval/sample_chunks.py
    PYTHONPATH=. .venv/Scripts/python.exe eval/sample_chunks.py --seed 42 --pool 120

输出：
    eval/candidates.jsonl  —— 候选源块（后面交给 build_dataset.py 生成题目）
    eval/snapshot.json     —— 每个产品的 active_version 与 content_hash，用于冻结版本校验

规则：
    - 只取 kb_documents.active_version 对应的块（检索实际能命中的就是这些）
    - 每个产品的配额按块数占比分配，块多的多给
    - 按 section_path 归类后轮询抽取，避免整份卷子都落在“释义”和“总则”上
    - 过短的块（< 60 字，通常是单行条款）不参与，问不出好题目
"""

from __future__ import annotations

import argparse
import asyncio
import json
import random
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

from sqlalchemy import text

from app.infra.database import AsyncSessionFactory, engine

EVAL_DIR = Path(__file__).resolve().parent

# 章节归类：按 section_path 里的关键字判断，未命中归 other
BUCKET_RULES = [
    ("core", ("保障内容", "保险责任", "保障责任", "保险期间", "保障范围")),
    ("claim", ("保险金申请", "保险金给付", "理赔", "给付")),
    ("exclusion", ("免责", "责任免除", "不保")),
    ("glossary", ("释义", "名词")),
]
# 各类桶的抽中权重（轮询时按这个顺序优先取）
BUCKET_PRIORITY = ["core", "claim", "exclusion", "other", "glossary"]
MIN_CONTENT_LEN = 60


def classify(section_path: list[str]) -> str:
    joined = " ".join(section_path or [])
    for bucket, keywords in BUCKET_RULES:
        if any(k in joined for k in keywords):
            return bucket
    return "other"


def quota_for(chunk_count: int, total_chunks: int, pool: int, min_quota: int = 3) -> int:
    """按块数占比分配配额，每个产品至少 min_quota 条。"""
    raw = round(pool * chunk_count / total_chunks)
    return max(min_quota, raw)


def round_robin_pick(
    buckets: dict[str, list[dict]], quota: int, seen: set[str]
) -> list[dict]:
    """按 BUCKET_PRIORITY 的顺序轮询从各桶取块。

    seen 是全文指纹集合：p4/p5、p10/p11 共用同一份条款 PDF，同一段内容
    只会出现在其中一个产品的样本里，避免整份卷子里出现两道一模一样的题。
    """
    queues = {b: list(buckets.get(b, [])) for b in BUCKET_PRIORITY}
    picked: list[dict] = []
    while len(picked) < quota and any(queues.values()):
        for b in BUCKET_PRIORITY:
            if len(picked) >= quota:
                break
            while queues[b]:
                chunk = queues[b].pop()
                fingerprint = sha256(chunk["content"].strip().encode("utf-8")).hexdigest()
                if fingerprint in seen:
                    continue
                seen.add(fingerprint)
                picked.append(chunk)
                break
    return picked


async def load_active_chunks() -> tuple[list[dict], dict]:
    """读取每个产品 active_version 对应的父块，并返回版本快照。"""
    async with AsyncSessionFactory() as session:
        docs = (
            await session.execute(
                text(
                    "select d.product_id, d.active_version, d.content_hash, "
                    "d.clause_name, p.name "
                    "from kb_documents d join products p on p.id = d.product_id "
                    "where p.status = 'active' order by d.product_id"
                )
            )
        ).all()
        snapshot = {
            str(r.product_id): {
                "product_id": r.product_id,
                "name": r.name,
                "clause_name": r.clause_name,
                "active_version": r.active_version,
                "content_hash": r.content_hash,
            }
            for r in docs
        }
        rows = (
            await session.execute(
                text(
                    "select c.id::text as id, c.product_id, c.clause_name, c.section_path, "
                    "c.content, c.kb_version "
                    "from parent_chunks c "
                    "join kb_documents d on d.product_id = c.product_id "
                    "and d.active_version = c.kb_version "
                    "join products p on p.id = c.product_id "
                    "where p.status = 'active'"
                )
            )
        ).all()
    chunks = [dict(r._mapping) for r in rows if len((r.content or "").strip()) >= MIN_CONTENT_LEN]
    return chunks, snapshot


def sample(chunks: list[dict], pool: int, seed: int) -> list[dict]:
    rng = random.Random(seed)
    by_product: dict[int, list[dict]] = defaultdict(list)
    for c in chunks:
        by_product[c["product_id"]].append(c)

    total = len(chunks)
    seen: set[str] = set()
    picked: list[dict] = []
    for product_id in sorted(by_product, key=int):
        items = by_product[product_id]
        quota = quota_for(len(items), total, pool)
        buckets: dict[str, list[dict]] = defaultdict(list)
        for c in items:
            c["bucket"] = classify(c["section_path"])
            buckets[c["bucket"]].append(c)
        for b in buckets.values():
            rng.shuffle(b)
        chosen = round_robin_pick(buckets, quota, seen)
        for c in chosen:
            c["sample_id"] = f"p{product_id}-{len([x for x in picked if x['product_id'] == product_id]) + 1:03d}"
            picked.append(c)
    return picked


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pool", type=int, default=120, help="候选源块总数")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    try:
        chunks, snapshot = await load_active_chunks()
    finally:
        # 必须在同一个事件循环里释放连接池，否则 asyncpg 会报 Event loop is closed
        await engine.dispose()
    picked = sample(chunks, args.pool, args.seed)

    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    with (EVAL_DIR / "candidates.jsonl").open("w", encoding="utf-8") as f:
        for c in picked:
            f.write(
                json.dumps(
                    {
                        "sample_id": c["sample_id"],
                        "product_id": c["product_id"],
                        "product_name": snapshot[str(c["product_id"])]["name"],
                        "clause_name": c["clause_name"],
                        "kb_version": c["kb_version"],
                        "section_path": c["section_path"],
                        "bucket": c["bucket"],
                        "content": c["content"],
                        "source_chunk_ids": [c["id"]],
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
    (EVAL_DIR / "snapshot.json").write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # 打印分布，便于确认抽样合理
    by_product = defaultdict(int)
    by_bucket = defaultdict(int)
    for c in picked:
        by_product[c["product_id"]] += 1
        by_bucket[c["bucket"]] += 1
    print(f"active chunks(total>= {MIN_CONTENT_LEN} chars): {len(chunks)}")
    print(f"picked: {len(picked)} -> eval/candidates.jsonl")
    print("per product:", dict(sorted(by_product.items())))
    print("per bucket:", dict(by_bucket))


if __name__ == "__main__":
    asyncio.run(main())
