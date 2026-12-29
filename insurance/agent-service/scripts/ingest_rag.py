"""本地同步重建知识库（不依赖 RabbitMQ / Celery worker）。

用法：
    python scripts/ingest_rag.py              # 全量上架产品强制重建（新版本）
    python scripts/ingest_rag.py 6 12         # 只重建指定产品

流程与 worker 完全一致：scan_and_enqueue 创建 kb_ingest_jobs（force=True），
再在当前进程里逐个调用 process_ingest_job（构建新版本 → 原子切换 active → 清理旧版本）。
生产/容器环境请使用 celery worker + beat（见 deploy/docker-compose.yml 的 worker / beat 服务）。
"""

import argparse
import asyncio
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.core.config import settings
from app.core.logging import configure_logging, get_logger
from app.infra.database import close_database
from app.modules.kb.runner import process_ingest_job
from app.modules.kb.sync import ScanOutcome, scan_and_enqueue

configure_logging(settings.logging.level)
logger = get_logger(__name__)


async def _run_outcome(outcome: ScanOutcome) -> None:
    logger.info(
        "知识库入库任务创建完成",
        created=outcome.created,
        existing=outcome.existing,
        skipped=outcome.skipped,
        missing_files=outcome.missing_files,
    )
    created_ids = set(outcome.created_job_ids)
    for job in outcome.jobs:
        if job.id not in created_ids:
            # 已有进行中的任务（可能正由 worker 执行），本地脚本不重复执行
            continue
        logger.info(
            "开始处理保险产品",
            job_id=job.id,
            product_id=job.product_id,
            product_name=job.clause_name,
            target_version=job.target_version,
        )
        result = await process_ingest_job(job.id)
        logger.info("处理结束", job_id=job.id, product_id=job.product_id, result=result)


async def main(product_ids: list[int]) -> None:
    try:
        if product_ids:
            for product_id in product_ids:
                outcome = await scan_and_enqueue(
                    trigger_type="manual",
                    product_id=product_id,
                    force=True,
                    dispatch=False,
                )
                await _run_outcome(outcome)
        else:
            outcome = await scan_and_enqueue(
                trigger_type="manual",
                force=True,
                dispatch=False,
            )
            await _run_outcome(outcome)
    finally:
        await close_database()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="本地同步重建知识库")
    parser.add_argument(
        "product_ids",
        nargs="*",
        type=int,
        help="要重建的保险产品主键列表；不传表示全量上架产品",
    )
    args = parser.parse_args()
    asyncio.run(main(args.product_ids))
