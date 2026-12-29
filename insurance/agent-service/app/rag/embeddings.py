"""向量化后端：本地 ollama 或阿里 DashScope API（两者都输出 1024 维）。

EMBEDDING_PROVIDER=dashscope 时不依赖本地 ollama 容器（省约 1.2G 内存），
embedding 走 DashScope 的 text-embedding-v4。

注意：换后端后 Milvus 里的旧向量与新模型不兼容，必须重跑一次 ingest
（scripts/ingest_rag.py 或 worker 重建），否则检索结果会错乱。
"""

from langchain_core.embeddings import Embeddings


class DashScopeEmbeddings1024(Embeddings):
    """DashScope text-embedding 封装，显式指定维度（langchain_community 的
    DashScopeEmbeddings 不支持 dimension 参数，默认 v1 模型只有 1536 维）。"""

    # DashScope 单次最多 10 条
    BATCH = 10

    def __init__(self, model: str, api_key: str, dimensions: int = 1024) -> None:
        import dashscope

        if not api_key:
            raise RuntimeError("EMBEDDING_PROVIDER=dashscope 时必须配置 DASHSCOPE_API_KEY")
        dashscope.api_key = api_key
        self._client = dashscope.TextEmbedding
        self._model = model
        self._dimensions = dimensions

    def _call(self, texts: list[str], text_type: str) -> list[list[float]]:
        vectors: list[list[float]] = []
        for start in range(0, len(texts), self.BATCH):
            batch = texts[start : start + self.BATCH]
            resp = self._client.call(
                model=self._model,
                input=batch,
                dimension=self._dimensions,
                text_type=text_type,
            )
            if resp.status_code != 200:
                raise RuntimeError(
                    f"DashScope embedding 失败: {resp.status_code} {resp.message}"
                )
            items = sorted(resp.output["embeddings"], key=lambda x: x["text_index"])
            vectors.extend(item["embedding"] for item in items)
        return vectors

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._call(list(texts), "document")

    def embed_query(self, text: str) -> list[float]:
        return self._call([text], "query")[0]
