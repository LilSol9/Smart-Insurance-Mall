"""Ragas 评测第 4 步：把 60 道题在真实检索链路上跑一遍，产出 ragas 需要的字段。

用法（在 agent-service 目录）：
    PYTHONPATH=. .venv/Scripts/python.exe eval/run_eval.py

对 dataset.jsonl 每道题：
    1. 校验样本的 kb_version 与 kb_documents.active_version 一致（不一致说明知识库重建过）
    2. get_retriever().retrieve(question, k=3, product_id)   —— 与 query_product_clause 工具相同
    3. 用 DeepSeek 基于召回块生成答案（答案只允许引用给定内容，没有就回答条款未包含）
    4. 写出 eval/run_result.jsonl：
       user_input / retrieved_contexts / response / reference / retrieved_chunk_ids /
       hit@3 / product_id / ...

检索阶段串行（Milvus 客户端不是并发安全的），生成阶段并发。
"""

from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

from langchain.chat_models import init_chat_model
from langchain_core.messages import HumanMessage, SystemMessage
from sqlalchemy import text

from app.core.config import settings
from app.infra.database import AsyncSessionFactory, engine
from app.rag import get_retriever

EVAL_DIR = Path(__file__).resolve().parent
K = 3

ANSWER_PROMPT = """你是保险顾问。根据下面给出的条款片段回答用户的问题。

规则：
- 只能依据片段中的内容回答，禁止使用片段以外的知识补充。
- 数字、期限、比例、条件要照原文。
- 如果片段里没有相关信息，回答“条款中未提及”。

条款片段：
{contexts}"""


async def check_snapshot(dataset: list[dict]) -> None:
    async with AsyncSessionFactory() as session:
        rows = (
            await session.execute(
                text("select product_id, active_version from kb_documents")
            )
        ).all()
    current = {r.product_id: r.active_version for r in rows}
    mismatch = []
    for row in dataset:
        if row["kb_version"] != current.get(row["product_id"]):
            mismatch.append(
                (row["id"], row["product_id"], row["kb_version"], current.get(row["product_id"]))
            )
    if mismatch:
        samples = ", ".join(
            f"{i}(样本v{v} 现为v{c})" for i, _, v, c in mismatch[:5]
        )
        raise SystemExit(
            f"[版本不一致] {len(mismatch)} 条样本的 kb_version 与当前 active_version 不符：{samples}\n"
            "知识库重建过，请重新生成这些产品的题目（sample_chunks -> build_dataset -> pick_questions）。"
        )


async def answer(model, question: str, contexts: list[str], semaphore: asyncio.Semaphore) -> str:
    joined = "\n\n".join(f"[ref-{i:03d}]\n{c}" for i, c in enumerate(contexts, start=1))
    async with semaphore:
        resp = await model.ainvoke(
            [
                SystemMessage(content=ANSWER_PROMPT.format(contexts=joined)),
                HumanMessage(content=question),
            ]
        )
    content = resp.content if isinstance(resp.content, str) else str(resp.content)
    return content.strip()


def _write(out: Path, records: list[dict]) -> None:
    with out.open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + chr(10))


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", default=str(EVAL_DIR / "dataset.jsonl"))
    parser.add_argument("--out", default=str(EVAL_DIR / "run_result.jsonl"))
    parser.add_argument("--k", type=int, default=K)
    parser.add_argument("--concurrency", type=int, default=6)
    args = parser.parse_args()

    try:
        await _main(args)
    finally:
        await engine.dispose()


async def _main(args) -> None:

    dataset = [
        json.loads(line)
        for line in Path(args.dataset).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    await check_snapshot(dataset)
    print(f"版本校验通过：{len(dataset)} 条样本的 kb_version 与当前 active_version 一致")

    retriever = get_retriever()
    model = init_chat_model(
        model=settings.llm.chat_model,
        model_provider="deepseek",
        api_key=settings.llm.api_key,
        extra_body={"thinking": {"type": "disabled"}},
    )
    semaphore = asyncio.Semaphore(args.concurrency)

    records: list[dict] = []
    for idx, row in enumerate(dataset, start=1):
        try:
            chunks = await retriever.retrieve(row["user_input"], args.k, row["product_id"])
        except Exception as exc:  # noqa: BLE001
            print(f"[{idx}/{len(dataset)}] 检索失败 {row['id']}: {type(exc).__name__}: {exc}")
            chunks = []
        contexts = [c.content for c in chunks]
        chunk_ids = [str(c.id) for c in chunks]
        hit = bool(set(chunk_ids) & set(row["source_chunk_ids"]))
        print(
            f"[{idx}/{len(dataset)}] {row['id']} 召回={len(contexts)} hit@3={hit} "
            f"q={row['user_input'][:28]}..."
        )
        records.append(
            {
                "id": row["id"],
                "product_id": row["product_id"],
                "product_name": row["product_name"],
                "kb_version": row["kb_version"],
                "bucket": row["bucket"],
                "question_type": row["question_type"],
                "user_input": row["user_input"],
                "reference": row["reference"],
                "reference_contexts": row["reference_contexts"],
                "source_chunk_ids": row["source_chunk_ids"],
                "retrieved_contexts": contexts,
                "retrieved_chunk_ids": chunk_ids,
                "hit@3": hit,
            }
        )

    # 先把检索结果落盘：后续生成或评测中断时不用重跑检索
    _write(Path(args.out), records)

    # 生成阶段并发
    answers = await asyncio.gather(
        *[
            answer(model, r["user_input"], r["retrieved_contexts"], semaphore)
            for r in records
        ]
    )
    for r, a in zip(records, answers):
        r["response"] = a

    out = Path(args.out)
    with out.open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    hits = sum(1 for r in records if r["hit@3"])
    print(f"\n写出 {len(records)} 条 -> {out}")
    print(f"hit@3 = {hits}/{len(records)} = {hits / len(records):.3f}")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    finally:
        pass
