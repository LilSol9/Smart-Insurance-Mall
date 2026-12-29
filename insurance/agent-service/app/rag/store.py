from langchain_milvus import BM25BuiltInFunction, Milvus
from langchain_ollama import OllamaEmbeddings

from app.core.config import settings
from app.rag.embeddings import DashScopeEmbeddings1024

COLLECTION_NAME = "insurance_collection"


def _connection_args() -> dict:
    """本地 Milvus：uri=http://host:port；Zilliz Cloud：uri=https://xxx.zillizcloud.com + token。"""
    args = {"uri": settings.rag.milvus_url}
    if settings.rag.milvus_token:
        args["token"] = settings.rag.milvus_token
    return args


def create_embeddings():
    """按 EMBEDDING_PROVIDER 选向量化后端：ollama（默认，本地）或 dashscope（云端 API）。"""
    if settings.rag.embedding_provider.lower() == "dashscope":
        return DashScopeEmbeddings1024(
            model=settings.rag.embedding_model,
            api_key=settings.rag.dashscope_api_key,
            dimensions=settings.rag.embedding_dimensions,
        )
    return OllamaEmbeddings(
        model=settings.rag.embedding_model,
        dimensions=settings.rag.embedding_dimensions,
        base_url=settings.rag.ollama_base_url,
    )


def create_vector_store() -> Milvus:
    """创建 Milvus 向量库：dense(qwen3-embedding) + sparse(BM25 中文) 混合检索。

    API 进程用的是模块级单例（app.rag.__init__），
    worker（Celery prefork 子进程）每个任务独立创建/关闭，避免 fork 后复用 gRPC 连接。
    """
    embeddings = create_embeddings()
    return Milvus(
        embedding_function=embeddings,
        collection_name=COLLECTION_NAME,
        builtin_function=BM25BuiltInFunction(
            analyzer_params={"type": "chinese"}
        ),
        vector_field=["dense", "sparse"],
        connection_args=_connection_args(),
        auto_id=True,
    )
