from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_core.documents import Document
from config import config


class VectorStoreManager:
    def __init__(self):
        self.store_path = config.VECTOR_STORE_PATH
        self.embedding_function = HuggingFaceEmbeddings(
            model_name=config.EMBEDDING_MODEL
        )
        self.vector_store = None

    def create_store(self, documents: list[Document]):
        self.vector_store = Chroma.from_documents(
            documents,
            embedding=self.embedding_function,
            persist_directory=self.store_path
        )

    def add_documents(self, documents: list[Document]):
        if not self.vector_store:
            self.load_store()
        self.vector_store.add_documents(documents)

    def load_store(self):
        self.vector_store = Chroma(
            embedding_function=self.embedding_function,
            persist_directory=self.store_path
        )

    def similarity_search(self, query: str, k: int = 5):
        if not self.vector_store:
            raise ValueError("向量库未初始化")
        return self.vector_store.similarity_search(query, k)

    def similarity_search_with_score(self, query: str, k: int = 5):
        if not self.vector_store:
            raise ValueError("向量库未初始化")
        return self.vector_store.similarity_search_with_score(query, k)
