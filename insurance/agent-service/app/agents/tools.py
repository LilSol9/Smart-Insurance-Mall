import json
from decimal import Decimal

from langchain.tools import ToolRuntime, tool
from langgraph.config import get_stream_writer
from langgraph.types import interrupt

from fastapi.encoders import jsonable_encoder
from app.agents.schemas import InsuranceAgentContext
from app.common.user import User  # noqa: F401  注册 users 表，供 insurance_plans 外键解析
from app.infra.database import AsyncSessionFactory
from app.modules.insurance_plan.schemas import InsurancePlanCreate
from app.modules.insurance_plan.service import InsurancePlanService
from app.modules.product.service import ProductService


def emit_tool_progress(tool_name: str) -> None:
    """向 SSE 流写一条工具进度事件。

    全缓冲模式下回复文本不会边生成边推，前端靠 `progress` 事件在占位行显示
    “正在筛选候选产品…”之类的进度文案。非流式上下文（脚本直接调用工具）忽略。
    """
    try:
        writer = get_stream_writer()
        writer({"type": "progress", "stage": "tool_start", "tool": tool_name})
    except Exception:  # noqa: BLE001 - 没有 stream writer 时直接跳过
        pass


@tool
async def query_candidate_products(
    categories: list[str],
    premium_min: Decimal | None = None,
    limit_per_category: int = 5,
) -> list[dict]:
    """根据险种和保费条件查询可用于推荐的候选保险产品。

    当用户咨询具体保险产品或需要保险产品推荐时使用。

    Args:
        categories: 产品分类列表，可选值为 medical、
            critical_illness、life、accident。
        premium_min: 最低保费上限，可选参数，只返回最低保费小于该值的产品。
        limit_per_category: 每个险种最多返回的产品数量，可选参数，默认5。
    """
    emit_tool_progress("query_candidate_products")

    async with AsyncSessionFactory() as session:
        service = ProductService(session)
        products = await service.list_candidates(
            categories=categories,
            premium_min=premium_min,
            limit_per_category=limit_per_category,
        )
    # 把结果转为JSON返回给LLM，方便LLM阅读
    return jsonable_encoder(products)

@tool
async def save_insurance_plan(
    plan: InsurancePlanCreate,
    runtime: ToolRuntime[InsuranceAgentContext],
) -> dict[str, str]:
    """
    保存当前用户的保险推荐方案。
    当你查询完候选产品后，根据用户画像、候选产品生成保险组合方案，保存到数据库。
    保存前会中断并请用户确认方案。
    """
    emit_tool_progress("save_insurance_plan")

    # 中断执行，把方案交给用户确认（Day11 人工确认）
    decision = interrupt({
        "plan": plan.model_dump(mode="json"),
        "confirm_info": "是否确认保存这份保险推荐方案？",
        "action": ["approve", "reject"],
    })
    # 如果用户拒绝，则不继续保存
    if decision.get("action") != "approve":
        return {"message": f"用户取消保存保险方案, 原因:{decision.get('reject_reason')}"}

    async with AsyncSessionFactory() as session:
        service = InsurancePlanService(session)
        plan_id = await service.create_plan(
            user_id=runtime.context.user_id,
            data=plan,
        )

    return {
        "plan_id": str(plan_id),
        "message": "保险方案保存成功",
    }


@tool
async def query_product_clause(
        query: str,
        product_name: str,
        k: int = 3,
) -> str:
    """查询指定保险产品的条款内容。

    Args:
        query: 需要从保险条款中查询的问题。
        product_name: 保险产品名称（可以是名称中的关键词，如“达尔文12号”）。
        k: 返回的文档数量，默认3。
    """
    from sqlalchemy import select
    from app.modules.product.models import Product
    from app.rag import get_retriever

    emit_tool_progress("query_product_clause")

    # 按产品名（模糊匹配）查产品ID，避免模型凭空猜 product_id
    async with AsyncSessionFactory() as session:
        products = (
            await session.scalars(
                select(Product).where(Product.name.ilike(f"%{product_name}%"))
            )
        ).all()

    if not products:
        return f"没有找到名称包含“{product_name}”的保险产品，请确认产品名称。"

    product = products[0]
    chunks = await get_retriever().retrieve(query, k, product.id)
    if not chunks:
        return f"没有查询到“{product.name}”的相关保险条款。"

    # 给每个召回的条款片段编号，前端根据编号展示引用来源
    sources = {
        f"ref-{i:03d}": {
            "product_id": chunk.product_id,
            "clause_name": chunk.clause_name,
            "section_path": chunk.section_path,
            "content": chunk.content,
            # 条款版本：知识库重建切换后引用卡片可展示当前生效版本
            "kb_version": chunk.kb_version,
        }
        for i, chunk in enumerate(chunks, start=1)
    }

    # 把引用信息写入 custom 事件流，SSE 转换后发给前端
    writer = get_stream_writer()
    writer({"type": "additional_info", "data": sources})

    return json.dumps(sources, ensure_ascii=False)