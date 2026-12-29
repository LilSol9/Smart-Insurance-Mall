"""Ragas 评测数据集第 2 步：把候选源块变成题目（Q/A）。

用法（在 agent-service 目录）：
    PYTHONPATH=. .venv/Scripts/python.exe eval/build_dataset.py
    PYTHONPATH=. .venv/Scripts/python.exe eval/build_dataset.py --limit 5   # 先冒烟 5 条

输入：eval/candidates.jsonl（由 sample_chunks.py 生成）
输出：eval/dataset_raw.jsonl —— 每题一行，含：
    id / product_id / product_name / kb_version / section_path / bucket /
    user_input / reference / reference_contexts / source_chunk_ids / question_type

做法：每条候选块调一次 DeepSeek，要求只能根据给定条款片段出题，
出 1 道题并给出「只能引用原文的证据」的参考答案；同时标注题型。
"""

from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

from langchain.chat_models import init_chat_model
from langchain_core.messages import HumanMessage, SystemMessage

from app.core.config import settings

EVAL_DIR = Path(__file__).resolve().parent

SYSTEM_PROMPT = """你是保险条款评测题出题人。根据下面给定的条款片段出 1 道中文问题，并给出参考答案。

规则：
1. 问题必须是真实用户会问的话（口语化），不要照抄条款原文的句式。
2. 参考答案只能来自给定片段，数字、期限、比例、条件必须与原文一致；原文没写的不要补。
3. 如果片段信息不足以出一道独立可回答的问题（例如只是目录、页眉或残句），返回 {"skip": true}。
4. 题型从以下选一个：
   - fact_lookup：直接问一个事实（等待期多少天、保额上限）
   - condition：问范围/条件/除外（哪些情况不赔、谁可以投保）
   - multi_hop：需要结合片段里两处以上信息才能回答
   - paraphrase：把条款内容换一种口语说法来问
5. 只输出 JSON，不要 markdown 代码块、不要解释。

输出格式：
{"question": "...", "answer": "...", "question_type": "fact_lookup"}"""


def build_model():
    return init_chat_model(
        model=settings.llm.chat_model,
        model_provider="deepseek",
        api_key=settings.llm.api_key,
    )


def strip_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
    start, end = text.find("{"), text.rfind("}")
    return json.loads(text[start : end + 1])


async def make_one(model, cand: dict, semaphore: asyncio.Semaphore) -> dict | None:
    context = cand["content"]
    prompt = (
        f"产品名称：{cand['product_name']}\n"
        f"条款章节：{' / '.join(cand['section_path'])}\n"
        f"条款片段：\n{context}\n"
    )
    async with semaphore:
        try:
            resp = await model.ainvoke(
                [SystemMessage(content=SYSTEM_PROMPT), HumanMessage(content=prompt)]
            )
        except Exception as exc:  # noqa: BLE001
            print(f"[skip] {cand['sample_id']} 调用失败: {type(exc).__name__}: {exc}")
            return None
    raw = resp.content if isinstance(resp.content, str) else str(resp.content)
    try:
        data = strip_json(raw)
    except Exception:  # noqa: BLE001
        print(f"[skip] {cand['sample_id']} 返回不是合法 JSON: {raw[:80]}")
        return None
    if data.get("skip") or not data.get("question") or not data.get("answer"):
        return None

    return {
        "id": cand["sample_id"],
        "product_id": cand["product_id"],
        "product_name": cand["product_name"],
        "clause_name": cand["clause_name"],
        "kb_version": cand["kb_version"],
        "section_path": cand["section_path"],
        "bucket": cand["bucket"],
        "source_chunk_ids": cand["source_chunk_ids"],
        "user_input": data["question"].strip(),
        "reference": data["answer"].strip(),
        "reference_contexts": [context],
        "question_type": data.get("question_type", "fact_lookup"),
    }


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=0, help="只处理前 N 条（冒烟用）")
    parser.add_argument("--concurrency", type=int, default=5)
    parser.add_argument("--in", dest="infile", default=str(EVAL_DIR / "candidates.jsonl"))
    parser.add_argument("--out", default=str(EVAL_DIR / "dataset_raw.jsonl"))
    args = parser.parse_args()

    candidates = [
        json.loads(line)
        for line in Path(args.infile).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if args.limit:
        candidates = candidates[: args.limit]

    model = build_model()
    semaphore = asyncio.Semaphore(args.concurrency)
    results = await asyncio.gather(*(make_one(model, c, semaphore) for c in candidates))
    rows = [r for r in results if r is not None]

    out = Path(args.out)
    with out.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    from collections import Counter

    print(f"candidates={len(candidates)} generated={len(rows)} -> {out}")
    print("by type:", dict(Counter(r["question_type"] for r in rows)))
    print("by bucket:", dict(Counter(r["bucket"] for r in rows)))


if __name__ == "__main__":
    asyncio.run(main())
