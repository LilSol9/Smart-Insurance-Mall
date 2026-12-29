"""Ragas 评测第 5 步：对 run_result.jsonl 计算四大指标。

指标（ragas 0.2.x）：
    faithfulness        答案是否忠实于召回片段（有没有编造）
    answer_relevancy    答案与问题的相关程度（需要 embedding）
    context_precision   召回的片段里相关内容的占比 / 排序质量
    context_recall      参考答案里的信息在召回片段里被覆盖了多少（需要 embedding）

用法（在 agent-service 目录）：
    PYTHONPATH=. .venv/Scripts/python.exe eval/run_ragas.py

环境说明（本机是 Python 3.14，踩到两个坑，代码里已经绕过）：
1. ragas 0.2.15 的 llms/base.py 会 import langchain_community.chat_models.vertexai，
   当前 langchain-community 0.4.x 已删掉这个模块 -> import 前塞一个空模块垫片。
2. ragas.executor 在 import 时会调用 nest_asyncio.apply()，在 Python 3.14 上会破坏
   asyncio 的 task 上下文：任务里 asyncio.current_task() 为 None，导致
   asyncio.wait_for 报 "Timeout should be used inside a task"、openai SDK 的 sniffio
   报 "AsyncLibraryNotFoundError"。-> 把 nest_asyncio.apply 置空后再 import ragas。

结果落盘：eval/ragas_report.csv（逐题分数）、eval/ragas_summary.json（总均值 + 分桶均值）。
"""

from __future__ import annotations

import json
import sys
import types
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent

# ---- 坑 1：vertexai 模块垫片（必须在 import ragas 之前）----
_vertexai = types.ModuleType("langchain_community.chat_models.vertexai")


class _ChatVertexAI:  # pragma: no cover - 仅占位
    pass


_vertexai.ChatVertexAI = _ChatVertexAI
sys.modules.setdefault("langchain_community.chat_models.vertexai", _vertexai)

# ---- 坑 2：禁用 nest_asyncio 补丁（必须在 import ragas 之前）----
import nest_asyncio  # noqa: E402

nest_asyncio.apply = lambda *args, **kwargs: None  # type: ignore[assignment]

from langchain.chat_models import init_chat_model  # noqa: E402
from langchain_ollama import OllamaEmbeddings  # noqa: E402

from ragas import evaluate  # noqa: E402
from ragas.dataset_schema import EvaluationDataset, SingleTurnSample  # noqa: E402
from ragas.embeddings import LangchainEmbeddingsWrapper  # noqa: E402
from ragas.llms import LangchainLLMWrapper  # noqa: E402
from ragas.metrics import (  # noqa: E402
    answer_relevancy,
    context_precision,
    context_recall,
    faithfulness,
)
from ragas.run_config import RunConfig  # noqa: E402

from app.core.config import settings  # noqa: E402

METRICS = [faithfulness, answer_relevancy, context_precision, context_recall]
METRIC_COLS = ["faithfulness", "answer_relevancy", "context_precision", "context_recall"]


def main() -> None:
    result_path = EVAL_DIR / "run_result.jsonl"
    rows = [
        json.loads(line)
        for line in result_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    print(f"读入 {len(rows)} 条 run_result")

    samples = [
        SingleTurnSample(
            user_input=r["user_input"],
            retrieved_contexts=r["retrieved_contexts"],
            response=r["response"],
            reference=r["reference"],
        )
        for r in rows
    ]
    dataset = EvaluationDataset(samples=samples)

    judge = init_chat_model(
        model=settings.llm.chat_model,
        model_provider="deepseek",
        api_key=settings.llm.api_key,
        extra_body={"thinking": {"type": "disabled"}},
    )
    embeddings = OllamaEmbeddings(
        model=settings.rag.embedding_model,
        base_url=settings.rag.ollama_base_url,
    )

    result = evaluate(
        dataset=dataset,
        metrics=METRICS,
        llm=LangchainLLMWrapper(judge),
        embeddings=LangchainEmbeddingsWrapper(embeddings),
        run_config=RunConfig(max_workers=16, timeout=180),
        show_progress=True,
    )

    df = result.to_pandas()
    for field in ("id", "product_id", "bucket", "question_type", "hit@3"):
        df[field] = [r[field] for r in rows]
    df.to_csv(EVAL_DIR / "ragas_report.csv", index=False, encoding="utf-8-sig")

    cols = [c for c in METRIC_COLS if c in df]
    summary: dict = {
        "n": len(df),
        "overall": {c: round(float(df[c].mean()), 4) for c in cols},
        "hit@3": round(sum(1 for r in rows if r["hit@3"]) / len(rows), 4),
    }
    for field in ("bucket", "question_type"):
        grouped = df.groupby(field)[cols].mean().round(4)
        summary[f"by_{field}"] = json.loads(grouped.to_json(orient="index"))

    (EVAL_DIR / "ragas_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"写出 {EVAL_DIR / 'ragas_report.csv'} 和 ragas_summary.json")


if __name__ == "__main__":
    main()
