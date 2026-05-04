from langchain_core.documents import Document
from typing import List


class Reranker:
    def __init__(self, model_name: str = "BAAI/bge-reranker-large"):
        from sentence_transformers import CrossEncoder
        self.model = CrossEncoder(model_name)

    def rerank(self, query: str, documents: List[Document], top_k: int = 3) -> List[Document]:
        if not documents:
            return []
        pairs = [[query, doc.page_content] for doc in documents]
        scores = self.model.predict(pairs)
        scored_docs = list(zip(documents, scores))
        scored_docs.sort(key=lambda x: x[1], reverse=True)
        reranked = [doc for doc, score in scored_docs[:top_k]]
        for doc, score in scored_docs[:top_k]:
            doc.metadata["rerank_score"] = float(score)
        return reranked
