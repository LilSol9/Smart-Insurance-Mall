# Ragas 离线评测（60 题）

## 流程（4 步，都是脚本，在 agent-service 目录执行）

| 步骤 | 脚本 | 输入 → 输出 |
|---|---|---|
| 1. 选源块 | `sample_chunks.py` | PG `parent_chunks`（active 版本，≥60 字）→ `candidates.jsonl`（122 块）、`snapshot.json`（各产品 active_version + content_hash） |
| 2. 出题 | `build_dataset.py` | `candidates.jsonl` → `dataset_raw.jsonl`（121 题，DeepSeek 依据片段出题 + 参考答案） |
| 3. 选 60 题 | `pick_questions.py` | `dataset_raw.jsonl` → `dataset.jsonl`（12 产品 × 5，按 bucket 轮转） |
| 4. 跑检索 + 作答 | `run_eval.py` | `dataset.jsonl` → `run_result.jsonl`（60 条：recalled contexts、response、hit@3） |
| 5. 评分 | `run_ragas.py` | `run_result.jsonl` → `ragas_report.csv`、`ragas_summary.json` |

运行（本机 venv，DeepSeek 走 .env；embedding 用本机 Ollama `qwen3-embedding:0.6b`）：

```bash
cd insurance/agent-service
PYTHONIOENCODING=utf-8 PYTHONPATH=. .venv/Scripts/python.exe eval/run_eval.py
PYTHONIOENCODING=utf-8 PYTHONPATH=. .venv/Scripts/python.exe eval/run_ragas.py
```

## 结果（2026-12-28，60 题，60/60 有答案）

| 指标 | 均值 |
|---|---|
| faithfulness | 0.9480 |
| answer_relevancy | 0.8081 |
| context_precision | 0.9333 |
| context_recall | 0.9722 |
| hit@3（源块是否在召回前 3） | 0.9833（59/60） |

按 bucket：`claim` 最好（cp/cr 均为 1.0），`core` 最弱（faithfulness 0.881 / context_precision 0.917），`exclusion` 的 context_precision 0.792 最低。

## 环境坑（Python 3.14）

- `ragas 0.2.15` 导入了 `langchain_community.chat_models.vertexai`（新版 langchain-community 已删）→ `run_ragas.py` 在 import 前塞空模块垫片。
- `ragas.executor` import 时调 `nest_asyncio.apply()`，在 3.14 上破坏 task 上下文（`asyncio.wait_for` 报 Timeout should be used inside a task、openai SDK 报 AsyncLibraryNotFoundError）→ 把 `nest_asyncio.apply` 置空后再 import ragas。
- ragas 用 `uv pip install --python .venv/Scripts/python.exe ragas==0.2.15` 装的，没写进 `pyproject.toml`。

## 已知偏差

- contexts 是直接调 `get_retriever().retrieve(query, 3, product_id)` 得到的（检索层评测），不是走 agent 工具调用返回的引用；如果要评端到端，应改为跑 orchestrator 并从 `additional_info` 取 contexts。
- `dataset.jsonl` 里 37/60 是带两个问号的复合问句，对 context_recall / answer_relevancy 有拉低作用，未做改写。
- p12-001 的 faithfulness 第一次判分返回 NaN（judge 解析失败），已重跑并回填为 1.0。
