# RAG 知识库增量更新：实现说明

目标：条款 PDF 或 `products.clause_name` 变化后，自动（定时轮询）或手动（接口）触发增量入库；新版本写完后原子切换，检索不中断；失败自动重试，重试耗尽进入死信队列。

## 1. 总体结构

```
            ┌──────────────────────── API 进程（FastAPI） ────────────────────────┐
 POST /api/v1/kb/reindex ──► KbService.reindex ──► scan_and_enqueue ──► PG: kb_ingest_jobs(pending)
            └───────────────────────────────────────────────────────┬─────────┘
                                                                    │ celery_app.send_task（仅投递）
                                                                    ▼
                                                       RabbitMQ: exchange kb.ingest(topic)
                                                     ┌──────────────┴───────────────┐
                                            queue kb.ingest              queue kb.schedule
                                            key kb.ingest.#              key kb.schedule
                                            (DLX → kb.ingest.dlx)        (kb.scan / kb.reconcile)
                                                     │                             │
                                                     ▼                             ▼
                                              celery worker（prefork）        celery beat（独立容器）
                                              kb.ingest_job                  kb-poll-scan / kb-reconcile
                                                     │
                                                     ▼
                     MinerU 解析 → LLM 规整 → 切块 → 新版本子块写 Milvus(kb_version=N)、父块写 PG(kb_version=N)
                                                     │
                                                     ▼
                     单事务切换：kb_documents.active_version=N 且 kb_ingest_jobs.status=success
                                                     │
                                                     ▼
                     清理旧版本（PG 父块 + Milvus 子块，expr: kb_version != N）
```

**分工**：RabbitMQ 只负责投递；`kb_ingest_jobs` 是唯一事实来源，`kb_documents` 记录每个产品当前生效版本。

## 2. 数据表（`deploy/postgres/init/03-init-kb-schema.sql`）

- `kb_documents`：每个产品一条（`product_id` 唯一）
  - `content_hash`：当前生效版本的源文件 SHA-256
  - `active_version`：当前生效版本号（检索只读这个版本）
  - `clause_name` / `source_path` / `parent_chunk_count` / `activated_at`
- `kb_ingest_jobs`：入库任务
  - `status`：`pending` → `running` → `success` / `failed`
  - `stage`：当前阶段 `parsing` / `optimizing` / `chunking` / `saving_milvus` / `saving_postgres` / `activating` / `cleaning`
  - `attempt` / `max_attempts`（默认 3）/ `error`
  - `trigger_type`：`poll` 定时 / `manual` 手动 / `sweep` 补偿
  - `queued_at`（最近一次投递时间）/ `started_at` / `finished_at` / `dead_lettered_at`
  - 唯一部分索引 `uq_kb_ingest_jobs_active_product ON (product_id) WHERE status IN ('pending','running')`：同一产品同时只允许一条进行中任务（去重兜底）
- `parent_chunks.kb_version INTEGER NOT NULL DEFAULT 1`：存量切块视为版本 1
- Milvus `insurance_collection` 的 `kb_version` 字段（INT64）：子块版本号，检索时 `product_id == X and kb_version == active_version`

## 3. 增量判断（`app/modules/kb/sync.py`）

`scan_and_enqueue(trigger_type, product_id, force)` 对每个上架产品：

1. 源文件为 `data/raw/kb/<products.clause_name>`，不存在则跳过并记入 `missing_files`。
2. 计算 SHA-256，与 `kb_documents` 对比；`content_hash` 与 `clause_name` 都没变 → 跳过。
3. **存量基线**：`kb_documents` 无记录但 `parent_chunks` 已有切块（版本化之前入库的历史数据）→ 按当前文件登记为版本 1 基线，不重复解析。
4. 该产品已有 `pending`/`running` 任务 → 复用（去重）；若排队期间文件又变，更新任务记录的 `content_hash`。
5. 否则新建 `kb_ingest_jobs`，`target_version = active_version + 1`，提交事务后投递 RabbitMQ（routing key `kb.ingest.<product_id>`）。

`force=true` 忽略 hash 强制重建；手动接口默认 `force=false`（增量）。

## 4. 执行与版本切换（`app/modules/kb/runner.py`、`app/rag/pipeline.py`）

- **原子认领**：`UPDATE kb_ingest_jobs SET status='running', attempt=attempt+1 WHERE id=? AND status='pending' RETURNING *`，重复消息直接跳过。
- **写新版本**：`RAGPipeline.ingest(product, kb_version, on_stage)` 把子块（带 `kb_version` 元数据）写入 Milvus、父块（带 `kb_version` 列）写入 PG；写入前只清理**同版本**残留（重试幂等），不触碰旧版本。
- **原子切换**：`kb_documents` UPSERT `active_version=N` + 任务置 `success` 在同一事务内完成。切换前检索仍读旧版本，切换后立刻读新版本，不会出现查不到内容的窗口。
- **清理旧版本**：`cleanup_old_versions` 删除 PG 中 `kb_version != N` 的父块与 Milvus 中 `kb_version != N` 的子块；失败只告警，不影响已生效版本。
- **检索**：`ParentChunkRetriever.retrieve` 先从 `kb_documents` 取 `active_version`（无记录按 1），混合检索表达式为 `product_id == X and kb_version == active_version`；父块缺失时跳过而不抛 KeyError。

## 5. 重试与死信

- 失败（解析/LLM/Milvus/PG 异常）且 `attempt < max_attempts`：任务回到 `pending`，记 `error`，按指数退避 `KB_RETRY_BACKOFF_SECONDS * 2^(attempt-1)`（默认 30s / 60s）延迟重投。
- 重试耗尽或超时回收时 `attempt >= max_attempts`：任务置 `failed`、写 `finished_at`，并向死信交换机 `kb.ingest.dlx` 投递 `kb.dead_letter`（队列 `kb.ingest.dead`），消费者记录 `dead_lettered_at` 并打 ERROR 日志。
- MQ 拓扑：exchange `kb.ingest`（topic，durable）；队列 `kb.ingest`（绑定 `kb.ingest.#`，`x-dead-letter-exchange=kb.ingest.dlx`，`x-dead-letter-routing-key=kb.ingest.dead`）；`task_acks_late=True`、`task_reject_on_worker_lost=True`、`worker_prefetch_multiplier=1`。
- **补偿**（beat 每 `KB_RECONCILE_INTERVAL_SECONDS`，默认 60s）：`kb.reconcile`
  - `pending` 且 `queued_at` 超过“最大退避 + 2×补偿间隔”仍未被消费 → 重投一次；
  - `running` 且 `started_at` 超过 `KB_LEASE_TIMEOUT_MINUTES`（默认 20 分钟）→ 还有次数则回 `pending` 重投，否则标 `failed` 进死信。
  - worker 启动时也会主动投递一次 `kb.reconcile`。
- broker 不可用：投递失败只记 warning 并返回 `False`，任务保持 `pending` 等补偿重投；API 响应中 `dispatch_failed` 体现。

## 6. 接口（`app/modules/kb/router.py`，无鉴权要求，与管理用途一致）

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/v1/kb/reindex` | body `{product_id?: int, force?: bool}`；返回 `{jobs, created, existing, skipped, baselined, missing_files, dispatch_failed}` |
| GET | `/api/v1/kb/jobs` | 查询参数 `status`（pending/running/success/failed）、`product_id`、`limit`(1-100)、`offset` |
| GET | `/api/v1/kb/jobs/{job_id}` | 单个任务状态/阶段/错误；不存在返回 404 `KB_JOB_NOT_FOUND` |
| GET | `/api/v1/kb/documents` | 每个产品当前生效版本（`active_version`、`content_hash`、`activated_at` 等） |

## 7. 部署（`deploy/docker-compose.yml`）

新增容器：

- `rabbitmq`（rabbitmq:3.13-management，5672 / 管理台 15672，健康检查 `rabbitmq-diagnostics -q ping`）
- `redis`（redis:7-alpine，6379；登录流程用，不承担队列）
- `worker`：`celery -A app.worker.celery_app worker -Q kb.ingest,kb.ingest.dead,kb.schedule -l info --concurrency=2`
- `beat`：`celery -A app.worker.celery_app beat -l info -s /tmp/celerybeat-schedule`

worker / beat 与 API 共用 `agent-service/Dockerfile`（`python:3.14-slim`，依赖取自 `pyproject.toml`），环境变量通过 YAML 锚点 `&kb-worker-env` 共享；worker 把 `../agent-service/data` 以只读挂载到 `/app/data`。

## 8. 配置（`app/core/config.py` → `MQSettings` / `KBSettings`）

| 环境变量 | 默认值 | 说明 |
| --- | --- | --- |
| `RABBITMQ_HOST` / `RABBITMQ_PORT` | `127.0.0.1` / `5672` | broker 地址 |
| `RABBITMQ_USER` / `RABBITMQ_PASSWORD` / `RABBITMQ_VHOST` | `insurance` / `insurance123` / `/` | broker 账号 |
| `RABBITMQ_INGEST_QUEUE` / `RABBITMQ_DEAD_QUEUE` / `RABBITMQ_SCHEDULE_QUEUE` | `kb.ingest` / `kb.ingest.dead` / `kb.schedule` | 队列名 |
| `KB_POLL_INTERVAL_MINUTES` | `10` | beat 轮询间隔（分钟） |
| `KB_RECONCILE_INTERVAL_SECONDS` | `60` | 补偿间隔（秒） |
| `KB_LEASE_TIMEOUT_MINUTES` | `20` | running 任务超时判定 |
| `KB_JOB_MAX_ATTEMPTS` | `3` | 最大尝试次数 |
| `KB_RETRY_BACKOFF_SECONDS` | `30` | 退避基数（秒） |

## 9. 本地 / 运维

- 本地无 MQ 时可同步重建：`python scripts/ingest_rag.py [product_id ...]`（与 worker 走同一个 `process_ingest_job`，force=True，不投递 MQ）。
- 手动重建：`curl -X POST localhost:8001/api/v1/kb/reindex -H 'Content-Type: application/json' -d '{"product_id": 12, "force": true}'`，然后轮询 `GET /api/v1/kb/jobs?product_id=12`。
- RabbitMQ 管理台：`http://<host>:15672`，可看 `kb.ingest` / `kb.ingest.dead` / `kb.schedule` 三个队列的堆积与 DLX 配置。
- 修改 `kb_documents.content_hash` 或替换 `data/raw/kb` 下同名 PDF 即可触发增量；`products.clause_name` 改成另一个文件名同样会触发。

## 10. 验证记录（2026-12-28，本机 PG 192.168.150.101 + Milvus 实库 + 本机 rabbitmq:3.13 容器 + 本机 celery 5.7 worker/beat）

- 12 个上架产品登记基线：`kb_documents.active_version=1`，`parent_chunk_count` 与原 `parent_chunks` 数量一致（共 551），重复扫描 `created=0 skipped=12`。
- 手动 `POST /api/v1/kb/reindex {product_id:12, force:true}` → 队列 `kb.ingest` 收到消息 → worker 执行失败流程：attempt 1→2→3 退避重试 → `failed` + `dead_lettered_at` 写入（用不存在的 product 99999 验证）。
- 正常入库：产品 12 真实任务（MinerU + LLM + Ollama embedding）`success`，`active_version` 1→2，`parent_chunks` 只剩版本 2（36 块），Milvus 版本 1 清 0 / 版本 2 有 38 块；检索返回的 chunk 全是 `kb_version=2`。
- beat 定时 `kb.reconcile` 正常发出并被 worker 消费；`kb.reconcile` 对陈旧 `pending` 重投、对超时 `running` 重新入队 / 超次数置 `failed` 均验证通过。
- 直接操作 Milvus：带 `kb_version` 元数据的 add / 按版本过滤检索 / `kb_version != N` 清理 均通过。
