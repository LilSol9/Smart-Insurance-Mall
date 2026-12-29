"""RAG 模块入口。

API 进程使用模块级单例（pipeline / retriever）；
Celery worker 只需要导入子模块（app.rag.pipeline / app.rag.store）
在每个任务里独立创建并关闭向量库，所以这里改为惰性初始化，
避免 worker fork 之前在父进程里建立 Milvus gRPC 连接。
"""

from typing import Any

_state: dict[str, Any] = {}

__all__ = ['pipeline', 'retriever', 'close_rag', 'create_vector_store']


def _ensure_initialized() -> None:
    if _state:
        return
    from app.rag.pipeline import RAGPipeline
    from app.rag.retriever import ParentChunkRetriever
    from app.rag.store import create_vector_store

    vector_store = create_vector_store()
    _state["vector_store"] = vector_store
    _state["pipeline"] = RAGPipeline(vector_store)
    _state["retriever"] = ParentChunkRetriever(vector_store)


def close_rag() -> None:
    """关闭RAG组件"""
    if not _state:
        return
    pipeline = _state.get("pipeline")
    vector_store = _state.get("vector_store")
    if pipeline is not None:
        pipeline.close()
    if vector_store is not None:
        vector_store.client.close()
    _state.clear()


def get_retriever() -> Any:
    """获取 API 进程共用的检索器单例。

    注意不要写 `from app.rag import retriever`：同名子模块 `app.rag.retriever`
    一旦被导入就会盖住模块级 __getattr__，拿到的是模块而不是单例。
    """
    _ensure_initialized()
    return _state["retriever"]


def get_pipeline() -> Any:
    """获取 API 进程共用的入库流水线单例（同 get_retriever 的注意事项）。"""
    _ensure_initialized()
    return _state["pipeline"]


def __getattr__(name: str) -> Any:
    if name in ("pipeline", "retriever"):
        _ensure_initialized()
        value = _state[name]
        # 导入同名子模块（app.rag.pipeline / app.rag.retriever）时，Python 会把模块对象挂在包上；
        # 这里覆盖回单例对象，保证 `from app.rag import retriever` 拿到的是检索器实例
        globals()[name] = value
        return value
    if name == "create_vector_store":
        from app.rag.store import create_vector_store

        return create_vector_store
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
