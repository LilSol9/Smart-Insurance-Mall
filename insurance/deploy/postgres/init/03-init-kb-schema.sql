-- 知识库增量更新：文档版本表 + 入库任务表
-- 版本号约定：parent_chunks.kb_version、Milvus collection 的 kb_version 字段与 kb_documents.active_version 三者对齐；
-- 存量数据（未带版本的切块）统一视为 kb_version = 1。

ALTER TABLE parent_chunks
    ADD COLUMN IF NOT EXISTS kb_version INTEGER NOT NULL DEFAULT 1;

CREATE INDEX IF NOT EXISTS idx_parent_chunks_product_version
    ON parent_chunks(product_id, kb_version);

CREATE TABLE IF NOT EXISTS kb_documents (
    id BIGSERIAL PRIMARY KEY,
    product_id BIGINT NOT NULL,
    clause_name VARCHAR(300) NOT NULL,
    source_path VARCHAR(500) NOT NULL,
    content_hash VARCHAR(64) NOT NULL,
    active_version INTEGER NOT NULL DEFAULT 1,
    parent_chunk_count INTEGER NOT NULL DEFAULT 0,
    activated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uk_kb_documents_product UNIQUE (product_id)
);

CREATE TABLE IF NOT EXISTS kb_ingest_jobs (
    id BIGSERIAL PRIMARY KEY,
    product_id BIGINT NOT NULL,
    clause_name VARCHAR(300) NOT NULL,
    content_hash VARCHAR(64) NOT NULL,
    target_version INTEGER NOT NULL,
    trigger_type VARCHAR(20) NOT NULL DEFAULT 'poll',
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    stage VARCHAR(30),
    attempt INTEGER NOT NULL DEFAULT 0,
    max_attempts INTEGER NOT NULL DEFAULT 3,
    error TEXT,
    queued_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    started_at TIMESTAMP WITH TIME ZONE,
    finished_at TIMESTAMP WITH TIME ZONE,
    dead_lettered_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_kb_ingest_jobs_status
        CHECK (status IN ('pending', 'running', 'success', 'failed')),
    CONSTRAINT chk_kb_ingest_jobs_trigger
        CHECK (trigger_type IN ('poll', 'manual', 'sweep'))
);

-- 去重兜底：同一产品同一时刻最多只允许一条排队中/执行中的任务
CREATE UNIQUE INDEX IF NOT EXISTS uq_kb_ingest_jobs_active_product
    ON kb_ingest_jobs(product_id)
    WHERE status IN ('pending', 'running');

CREATE INDEX IF NOT EXISTS idx_kb_ingest_jobs_status
    ON kb_ingest_jobs(status, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_kb_ingest_jobs_product
    ON kb_ingest_jobs(product_id, created_at DESC);

COMMENT ON TABLE kb_documents IS '知识库文档：每个保险产品一条，记录当前生效的条款版本与文件 hash';
COMMENT ON COLUMN kb_documents.product_id IS '关联的保险产品主键';
COMMENT ON COLUMN kb_documents.clause_name IS '当前生效版本对应的条款文件名（含 .pdf）';
COMMENT ON COLUMN kb_documents.source_path IS '条款源文件相对路径';
COMMENT ON COLUMN kb_documents.content_hash IS '当前生效版本的源文件 SHA-256，用于轮询比对';
COMMENT ON COLUMN kb_documents.active_version IS '当前生效的切块版本号，检索只读取该版本';
COMMENT ON COLUMN kb_documents.parent_chunk_count IS '当前生效版本的父块数量';
COMMENT ON COLUMN kb_documents.activated_at IS '当前生效版本切换为 active 的时间';

COMMENT ON TABLE kb_ingest_jobs IS '知识库入库任务：PG 为唯一事实来源，RabbitMQ 仅负责投递';
COMMENT ON COLUMN kb_ingest_jobs.product_id IS '需要入库/重建的保险产品主键';
COMMENT ON COLUMN kb_ingest_jobs.content_hash IS '任务对应源文件的 SHA-256';
COMMENT ON COLUMN kb_ingest_jobs.target_version IS '任务要构建的新版本号，成功后切换为 active_version';
COMMENT ON COLUMN kb_ingest_jobs.trigger_type IS '触发来源：poll 定时轮询 / manual 手动重建 / sweep 超时补偿';
COMMENT ON COLUMN kb_ingest_jobs.status IS '任务状态：pending 待执行 / running 执行中 / success 成功 / failed 失败';
COMMENT ON COLUMN kb_ingest_jobs.stage IS '当前执行阶段：parsing/optimizing/chunking/saving_milvus/saving_postgres/cleaning';
COMMENT ON COLUMN kb_ingest_jobs.attempt IS '已尝试次数（含首次执行）';
COMMENT ON COLUMN kb_ingest_jobs.max_attempts IS '最大尝试次数，超过后标记 failed 并投递死信队列';
COMMENT ON COLUMN kb_ingest_jobs.error IS '最近一次失败原因';
COMMENT ON COLUMN kb_ingest_jobs.queued_at IS '最近一次投递到 RabbitMQ 的时间，用于补偿扫描';
COMMENT ON COLUMN kb_ingest_jobs.dead_lettered_at IS '进入死信队列(kb.ingest.dead)的时间';
