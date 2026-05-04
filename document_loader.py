from pathlib import Path
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import PyPDFLoader, TextLoader
from langchain_core.documents import Document
import requests
from bs4 import BeautifulSoup
from config import config


class DocumentLoader:
    def __init__(self, chunk_size=None, chunk_overlap=None):
        self.chunk_size = chunk_size or config.CHUNK_SIZE
        self.chunk_overlap = chunk_overlap or config.CHUNK_OVERLAP
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=self.chunk_size,
            chunk_overlap=self.chunk_overlap,
            separators=["\n\n", "\n", "。", "，", " ", ""],
            length_function=len
        )

    def load_word(self, file_path) -> list[Document]:
        from docx import Document as DocxDocument
        doc = DocxDocument(file_path)
        text = "\n".join([para.text for para in doc.paragraphs if para.text.strip()])
        return [Document(page_content=text, metadata={"source": str(file_path), "type": "word"})]

    def load_pdf(self, file_path) -> list[Document]:
        loader = PyPDFLoader(file_path)
        return loader.load()

    def load_txt(self, file_path) -> list[Document]:
        loader = TextLoader(file_path, encoding="utf-8")
        return loader.load()

    def load_url(self, url) -> list[Document]:
        response = requests.get(url, timeout=10)
        soup = BeautifulSoup(response.content, 'html.parser')
        for tag in soup(['nav', 'footer', 'header', 'aside']):
            tag.decompose()
        text = soup.get_text(separator='\n', strip=True)
        return [Document(page_content=text, metadata={"source": url, "type": "web"})]

    def split_documents(self, documents: list[Document]) -> list[Document]:
        return self.text_splitter.split_documents(documents)

    def load_folder(self, directory: str) -> list[Document]:
        path = Path(directory)
        all_chunks = []
        for file_path in path.rglob('*'):
            if not file_path.is_file():
                continue
            suffix = file_path.suffix.lower()
            if suffix == '.pdf':
                docs = self.load_pdf(str(file_path))
            elif suffix in ('.doc', '.docx'):
                docs = self.load_word(str(file_path))
            elif suffix == '.txt':
                docs = self.load_txt(str(file_path))
            else:
                continue
            chunks = self.split_documents(docs)
            all_chunks.extend(chunks)
            print(f"  [加载] {file_path.name} -> {len(chunks)} 个片段")
        return all_chunks

    def load_single_file(self, file_path: str) -> list[Document]:
        path = Path(file_path)
        suffix = path.suffix.lower()
        if suffix == '.pdf':
            docs = self.load_pdf(file_path)
        elif suffix in ('.doc', '.docx'):
            docs = self.load_word(file_path)
        elif suffix == '.txt':
            docs = self.load_txt(file_path)
        else:
            raise ValueError(f"不支持的文件格式: {suffix}")
        return self.split_documents(docs)
