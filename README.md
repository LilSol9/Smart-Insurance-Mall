# 智能保险商城 · Smart Insurance Mall

面向个人用户的**保险产品导购 + AI 顾问**一体化全栈项目：一边给可以按保障责任、价格、公司筛选的产品目录，一边让对话式顾问基于产品条款原文（RAG + 引用溯源）回答问题，并支持从"看懂"到"申请投保"的完整链路。

- 前端：React 18 + Vite + TypeScript + antd 5（深墨蓝 × 黄铜金视觉体系）
- 后端：FastAPI + LangGraph 多 Agent 编排 + SSE 流式输出
- 检索：Milvus / Zilliz Cloud（dense + BM25 混合检索）+ DashScope embedding / rerank
- 数据：PostgreSQL 16 + Redis 7 + RabbitMQ + Celery
- 鉴权：JWT（HS256）双 Token —— 30 分钟 access token 存内存 + 7 天 refresh token 放 httpOnly Cookie（Redis 存 jti 白名单）

## 功能特性

| 模块 | 能力 |
|---|---|
| 首页 | 顾问优先的提问入口、分类目录（左侧栏 / 窄屏横向滚动）、产品长卡列表、右侧详情抽屉 |
| 智能顾问 | 多轮对话、流式回答（SSE）、条款引用卡片（可点开查看条款原文）、澄清追问、方案建议 |
| 产品申请 | 五步式投保流程（保费试算 → 客户告知 → 健康告知 → 保单信息 → 确认支付），支持人工客服转接与人工接管 |
| 账号体系 | 用户名 / 邮箱注册登录、双 Token 续期、登录失败限流（5 次锁 15 分钟，前端 429 倒计时） |
| 安全护栏 | 入口护栏（Prompt 注入 / 违规请求 → 转人工）、出口缓冲审核（`progress` 阶段可视化）、失败兜底话术 |
| 知识库 | 12 款产品（10 份条款 PDF）自动入库（MinerU 解析 → 分块 → 向量化），支持增量更新、版本切换、任务查询 |

## 系统架构

```text
                      ┌──────────────────────────────────────────────┐
                      │  React 18 + Vite + antd 5（/、/advisor、/apply）│
                      └───────────────────────┬──────────────────────┘
                                              │ /api/*（同源代理）
                      ┌───────────────────────▼──────────────────────┐
                      │  FastAPI  api-service                        │
                      │  auth · products · chat(SSE) · chat-threads  │
                      └──┬───────────┬───────────────┬───────────────┘
        入口护栏/出口审核  │           │               │ 读写
                      ┌──▼─────┐ ┌───▼─────┐   ┌────▼─────┐
                      │LangGraph│ │PostgreSQL│   │  Redis   │
                      │多 Agent │ │ 业务数据 │   │jti 白名单│
                      └──┬───┬──┘ └──────────┘   │登录限流  │
                         │   │                   └──────────┘
              RAG 检索   │   │ 工具调用
             ┌───────────▼┐ ┌▼──────────────────┐
             │ Milvus /   │ │ DeepSeek（对话生成）│
             │ Zilliz Cloud│ └───────────────────┘
             │ dense+BM25 │
             └─────┬──────┘
                   │ embedding / rerank（DashScope API）
─── 知识库入库链路 ──────────────────────────────────────────────
 条款 PDF → MinerU 解析 → 分块 → DashScope embedding → 向量写入
    ↑ Celery beat 定时轮询 + 手动 reindex（RabbitMQ 队列，版本化切换）
```

### 多 Agent 编排

| Agent | 职责 |
|---|---|
| `intent_router` | 意图识别与路由（产品咨询 / 方案建议 / 理赔 / 闲聊 / 转人工） |
| `insurance_advisor` | 产品问答与方案建议，调用 RAG 检索工具并回传引用来源 |
| `claim` | 理赔咨询（流程、材料、时限） |
| `chitchat` | 闲聊与礼貌兜底 |
| `fallback` | 无法回答时的统一兜底话术 |
| `human_handoff` | 触发转人工（写入 `handoff_tickets` 工单表） |
| `guard` | 入口拦截 + 出口缓冲审核 |

### SSE 事件协议（`POST /api/v1/chat`）

| event | 说明 |
|---|---|
| `progress` | 阶段提示（`guard_check` 内容审核中等），前端显示进度态 |
| `message` | 助手正文（增量 / 最终文本，含 `[ref-xxx]` 引用标记） |
| `additional_info` | 附加数据：引用条款来源（文件名、原文片段）、方案信息等 |
| `interrupt` | 需要用户补充信息 / 确认（如方案试算字段） |
| `handoff` | 转人工（含工单号、原因分类） |
| `done` | 流结束，`data: [DONE]` |

## 目录结构

```text
insurance/
  agent-service/                 # FastAPI 后端
    app/
      agents/                    # LangGraph 多 Agent：intent_router / insurance_advisor / claim / chitchat / fallback / human_handoff / guard
      modules/                   # 业务模块：auth / chat / chat_threads / handoff / insurance_plan / kb / policy / product
      rag/                       # 知识库检索：embeddings / retriever / pipeline / repository / store
      worker/                    # Celery worker + beat（知识库增量更新）
      core/ infra/ common/       # 配置、数据库、日志、公共工具
    data/raw/                    # 知识库源文件（条款 PDF、费率表）
    tests/  eval/  scripts/      # 测试、评测、脚本（含 seed_demo_user.py）
  frontend/                      # React 18 + Vite + antd 5
    src/pages/                   # HomePage（首页）/ AdvisorPage（顾问）/ ApplicationPage（申请）
    src/components/              # 产品长卡与抽屉、登录弹窗、Brand、chat/*（引用来源、方案卡片、阶段提示）
    src/theme.css  styles.css    # v2 设计令牌（深墨蓝 × 黄铜金）与组件样式
  deploy/                        # docker-compose（prod / local）+ 初始化 SQL + 部署说明
docs/                            # 交互规范、视觉规范、知识库增量更新说明、原型稿
```

## 快速开始

### 1. 依赖服务（PostgreSQL / Redis / RabbitMQ / Milvus）

```bash
cd insurance/deploy
docker compose up -d            # 本地全量（含本地 Milvus）
```

只想先跑 API + 前端：只起 postgres 与 redis，向量库用 **Zilliz Cloud 免费 Serverless**，embedding 用 **DashScope API**（见 `deploy/README.md` 的云上路线，2 核 2 G 即可）。

### 2. 后端

```bash
cd insurance/agent-service
cp .env.example .env            # 填入数据库、Redis、模型 Key 等配置；.env 不入库
uv sync                         # Python >= 3.14
uvicorn app.main:app --reload --port 8001
```

### 3. 前端

```bash
cd insurance/frontend
npm install
npm run dev                     # http://localhost:5173（/api 代理到 127.0.0.1:8001）
npm run build                   # tsc -b && vite build
```

### 4. 演示账号与知识库

```bash
# 创建演示账号并写入演示数据（默认 demo / demo123456，上线前请修改）
uv run python scripts/seed_demo_user.py

# 手动触发知识库重建（单产品或全量），或交给 beat 定时轮询
curl -X POST http://127.0.0.1:8001/api/v1/kb/reindex -d '{"product_id": 1}'
```

## 主要配置项（`insurance/agent-service/.env`）

| 分组 | 变量 | 说明 |
|---|---|---|
| 应用 | `APP_NAME` `APP_PORT` `APP_DEBUG` | 服务名与监听端口（默认 8001） |
| 数据库 | `DB_HOST` `DB_PORT` `DB_NAME` `DB_USER` `DB_PASSWORD` | PostgreSQL 连接 |
| 对话模型 | `DEEPSEEK_API_KEY` `CHAT_MODEL` | DeepSeek 生成回答 |
| 向量库 | `MILVUS_URI` `MILVUS_TOKEN` `MILVUS_HOST` `MILVUS_PORT` | 填 `MILVUS_URI` 走 Zilliz Cloud，否则走本地 Milvus |
| 向量化 | `EMBEDDING_PROVIDER` `EMBEDDING_MODEL` `EMBEDDING_DIMENSIONS` `DASHSCOPE_API_KEY` | `dashscope`（text-embedding-v4，1024 维）或 `ollama`（本地） |
| 重排 | `RERANK_PROVIDER` `RERANK_MODEL` | `auto` / `milvus` / `dashscope`（gte-rerank-v2） |
| 鉴权 | `AUTH_SECRET_KEY` `AUTH_ACCESS_TOKEN_EXPIRE_MINUTES` `AUTH_REFRESH_TOKEN_EXPIRE_DAYS` `AUTH_REFRESH_GRACE_SECONDS` `AUTH_LOGIN_MAX_FAILURES` `AUTH_LOGIN_LOCK_SECONDS` | 双 Token 有效期、刷新宽限期、登录限流 |
| 队列 | `RABBITMQ_HOST` `RABBITMQ_PORT` `RABBITMQ_USER` `RABBITMQ_PASSWORD` | Celery broker |
| 知识库 | `KB_POLL_INTERVAL_MINUTES` `KB_RECONCILE_INTERVAL_SECONDS` `KB_LEASE_TIMEOUT_MINUTES` `KB_JOB_MAX_ATTEMPTS` `KB_RETRY_BACKOFF_SECONDS` | 轮询、租约、重试策略 |

> 更换 embedding 后端后旧向量作废，需要整体重新 ingest。

## 接口一览

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/v1/auth/register` / `login` / `refresh` / `logout` | 注册、登录、刷新令牌、登出 |
| GET | `/api/v1/products`、`/api/v1/products/candidates` | 产品列表、候选产品 |
| POST | `/api/v1/chat` | 顾问对话（SSE 流式） |
| GET / POST / PATCH / DELETE | `/api/v1/chat-threads`、`/{id}`、`/{id}/messages` | 会话列表、新建、重命名、删除、历史消息 |
| POST | `/api/v1/kb/reindex` | 手动触发知识库重建（单产品 / 全量） |
| GET | `/api/v1/kb/jobs`、`/jobs/{id}`、`/documents` | 入库任务与生效版本文档 |
| GET | `/health` | 健康检查 |

## 部署

生产部署见 [`insurance/deploy/README.md`](insurance/deploy/README.md)：`docker-compose.prod.yml` 一条命令拉起 postgres / redis / api / frontend，对外只暴露 80 端口，支持 `worker`（知识库增量更新）、`local-milvus`、`ollama` 等 profile 按需叠加。

- 2 核 2 G 机器建议加 4 G swap；云上推荐 Zilliz Cloud + DashScope，整套常驻约 0.7 G。
- nginx 对不存在的 `/assets/*` 直接返回 404，`/api/` 反代到 api 容器；上线 HTTPS 时再加 443 server 块与 80 → 443 跳转。

## 文档

- [`docs/interaction-spec.md`](docs/interaction-spec.md)：登录注册、未登录守卫、输出审核中、转人工、429 倒计时等交互约定与验收清单
- [`docs/visual-spec-v2.md`](docs/visual-spec-v2.md)：v2 视觉规范（深墨蓝色板、字体阶梯、首页 / 顾问 / 申请 / 弹窗结构与三档验收清单）
- [`docs/kb-incremental-update.md`](docs/kb-incremental-update.md)：知识库增量更新实现说明（数据表、增量判断、版本切换、重试与死信）
- [`docs/mockups/`](docs/mockups)：交互原型与布局结构稿
- [`insurance/deploy/README.md`](insurance/deploy/README.md)：生产部署与运维

## 注意

- `.env`、`insurance/deploy/milvus/user.yaml` 等含真实密钥的文件已在 `.gitignore` 中，请勿提交。
- 演示账号 `demo` / `demo123456` 仅用于体验，正式环境请修改或删除。
- 后端鉴权密钥由 `AUTH_SECRET_KEY` 提供；生产环境务必替换为强随机值并开启 HTTPS。
