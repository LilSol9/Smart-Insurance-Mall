from langchain_milvus import Milvus
from pymilvus import Function, FunctionType

from app.core.config import settings
from app.infra.database import AsyncSessionFactory
from app.modules.kb.repository import KbDocumentRepository
from app.rag.models import ParentChunk
from app.rag.repository import ParentChunkRepository
from app.core.logging import get_logger
logger = get_logger(__name__)

# 存量数据（未带版本号的切块）统一视为版本 1
DEFAULT_KB_VERSION = 1


def create_reranker(query: str) -> Function:
    """milvus的reranker function，这里采用ali的重排模型"""
    return Function(
        name="dashscope_semantic_ranker",
        input_field_names=["text"],
        function_type=FunctionType.RERANK,
        params={
            "reranker": "model",
            "provider": "ali",
            "model_name": "gte-rerank-v2",
            "queries": [query],
            "max_client_batch_size": 5,
        },
    )


def _result_field(item, name: str):
    """dashscope 的 ReRankResult 既是对象又像 dict，两种取法都兜一下。"""
    if isinstance(item, dict):
        return item.get(name)
    value = getattr(item, name, None)
    if value is not None:
        return value
    try:
        return item[name]
    except Exception:  # noqa: BLE001
        return None


def dashscope_rerank(query: str, docs: list, top_k: int) -> list:
    """应用侧调 DashScope gte-rerank。

    Zilliz Cloud 等托管 Milvus 不支持服务端 `provider: ali` 的 model reranker，
    所以把重排搬到应用侧：Milvus 负责 dense+BM25 混合召回，这里按 gte-rerank 分数重排。
    """
    import dashscope

    api_key = settings.rag.dashscope_api_key
    if not api_key:
        raise RuntimeError("RERANK_PROVIDER=dashscope 时必须配置 DASHSCOPE_API_KEY")
    dashscope.api_key = api_key

    resp = dashscope.TextReRank.call(
        model=settings.rag.rerank_model,
        query=query,
        documents=[doc.page_content for doc in docs],
        top_n=min(top_k, len(docs)),
        return_documents=False,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"DashScope rerank 失败: {resp.status_code} {resp.message}")

    results = getattr(resp.output, "results", None) or []
    ordered = sorted(
        results,
        key=lambda item: _result_field(item, "relevance_score") or 0.0,
        reverse=True,
    )
    picked = []
    for item in ordered:
        idx = _result_field(item, "index")
        if isinstance(idx, int) and 0 <= idx < len(docs):
            picked.append(docs[idx])
    return picked


class ParentChunkRetriever:

    def __init__(self, vector_store: Milvus):
        self.vector_store = vector_store
        logger.info("RAG Retriever 初始化完成✅️")

    async def retrieve(self, query: str, k: int, product_id: int) -> list[ParentChunk]:
        # 0.读取该产品当前生效的知识库版本（重建期间仍指向旧版本，检索不中断）
        async with AsyncSessionFactory() as session:
            document = await KbDocumentRepository(session).get_by_product_id(product_id)
        active_version = (
            document.active_version if document is not None else DEFAULT_KB_VERSION
        )

        # 1.在指定产品、指定生效版本内混合检索并重排，得到子块
        expr = f"product_id == {product_id} and kb_version == {active_version}"
        if settings.rag.rerank_backend == "dashscope":
            # 托管 Milvus（Zilliz Cloud）：不传服务端 reranker，先多召回再在应用侧重排
            candidates = await self.vector_store.asimilarity_search(
                query=query,
                k=max(k, 10),
                fetch_k=10,
                expr=expr,
            )
            try:
                child_chunks = dashscope_rerank(query, candidates, k)
            except Exception:  # noqa: BLE001
                # 重排失败不能让整条回答挂掉：退回混合召回的顺序
                logger.warning("DashScope rerank 失败，退回混合召回顺序", exc_info=True)
                child_chunks = candidates[:k]
        else:
            child_chunks = await self.vector_store.asimilarity_search(
                query=query,
                k=k,
                fetch_k=10,
                expr=expr,
                reranker=create_reranker(query),
            )

        # 2.提取parent_id，并按照召回顺序去重
        parent_ids = list(
            dict.fromkeys(  # 用dict.fromkeys对parent_id滤重
                child.metadata["parent_id"] for child in child_chunks
            )
        )
        if not parent_ids:
            return []

        # 3.根据parent_id批量查询父块
        async with AsyncSessionFactory() as session:
            repository = ParentChunkRepository(session)
            parent_chunks = await repository.list_by_ids(parent_ids)

        # 4.按照子块召回顺序组装父文档

        # 4.1.先组装dict[parent_id, parent_chunk]
        parent_chunk_map = {
            str(parent.id): parent
            for parent in parent_chunks
        }
        # 4.2.按照召回的parent_ids顺序遍历，再到dict中拿到parent
        #     （版本切换后旧版本父块会被清理，这里跳过已经不存在的父块，避免 KeyError）
        return [
            parent_chunk_map[parent_id]
            for parent_id in parent_ids
            if parent_id in parent_chunk_map
        ]
