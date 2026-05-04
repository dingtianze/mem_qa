from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough
from langchain_core.documents import Document

from config import config
from database import get_recent_history, create_message


class RAGChain:
    def __init__(self, vector_store_manager, reranker=None):
        self.vsm = vector_store_manager
        self.reranker = reranker

        self.llm = ChatOpenAI(
            model=config.LLM_MODEL,
            temperature=0.1,
            openai_api_key=config.OPENAI_API_KEY,
            openai_api_base=config.OPENAI_BASE_URL,
        )

        self.prompt = ChatPromptTemplate.from_messages([
            ("system", """你是一个企业知识库助手，基于检索到的参考资料和对话历史回答问题。

要求：
1. 严格基于参考资料回答，不要编造信息
2. 如果参考资料不足以回答问题，明确说明"根据现有资料无法确定"
3. 回答要简洁专业，适合企业内部使用
4. 引用来源时标注[文档名]
5. 注意对话历史中的上下文，保持回答连贯性

对话历史：
{history}

参考资料：
{context}"""),
            ("human", "{question}")
        ])
    def _format_history(self, history: list[dict]) -> str:
        lines = []
        for msg in history:
            role = "用户" if msg["role"] == "user" else "助手"
            lines.append(f"{role}: {msg['content']}")
        return "\n".join(lines)

    def _format_docs(self, docs: list[Document]) -> str:
        formatted = []
        for i, doc in enumerate(docs, 1):
            source = doc.metadata.get("source", "未知来源")
            content = doc.page_content.replace("\n", " ")[:500]
            formatted.append(f"[{i}] 来源: {source}\n内容: {content}")
        return "\n\n".join(formatted)

    def answer(self, question: str, conversation_id: int) -> dict:
        # 1. 加载对话历史
        history = get_recent_history(conversation_id, config.MAX_HISTORY)
        history_text = self._format_history(history)

        # 2. 检索文档
        try:
            initial_docs = self.vsm.similarity_search(question, k=config.TOP_K)
        except ValueError:
            initial_docs = []

        # 3. 重排序
        if self.reranker and initial_docs:
            final_docs = self.reranker.rerank(question, initial_docs, top_k=config.RERANK_TOP_K)
        else:
            final_docs = initial_docs[:config.RERANK_TOP_K]

        # 4. 构建上下文
        context = self._format_docs(final_docs) if final_docs else "暂无相关参考资料。"

        # 5. 生成回答
        messages = self.prompt.format_messages(
            history=history_text,
            context=context,
            question=question
        )
        response = self.llm.invoke(messages)

        # 6. 提取来源
        sources = []
        for doc in final_docs:
            sources.append({
                "content": doc.page_content[:200],
                "source": doc.metadata.get("source", "未知来源"),
                "score": doc.metadata.get("rerank_score", None),
            })

        # 7. 保存到数据库
        create_message(conversation_id, "user", question)
        create_message(conversation_id, "assistant", response.content, sources)

        return {
            "answer": response.content,
            "sources": sources,
        }

    def LCEL_chain(self, question: str, conversation_id: int) -> dict:
        history = get_recent_history(conversation_id, config.MAX_HISTORY)
        history_text = self._format_history(history)

        def _retrieve(q: str) -> list[Document]:
            docs = self.vsm.similarity_search(q, k=config.TOP_K)
            if self.reranker and docs:
                docs = self.reranker.rerank(q, docs, top_k=config.RERANK_TOP_K)
            return docs

        # LCEL 链：输入 dict → 检索 → 格式化上下文 → prompt → llm
        chain = (
            RunnablePassthrough.assign(
                retrieval=lambda x: _retrieve(x["question"])
            )
            | RunnablePassthrough.assign(
                context=lambda x: self._format_docs(x["retrieval"]) if x["retrieval"] else "暂无相关参考资料。"
            )
            | self.prompt
            | self.llm
        )

        # invoke 必须传入单个 dict
        response = chain.invoke({
            "question": question,
            "history": history_text,
        })

        # 单独拿 docs 用于来源引用
        docs = _retrieve(question)
        sources = []
        for doc in docs:
            sources.append({
                "content": doc.page_content[:200],
                "source": doc.metadata.get("source", "未知来源"),
                "score": doc.metadata.get("rerank_score", None),
            })

        # 保存到数据库
        create_message(conversation_id, "user", question)
        create_message(conversation_id, "assistant", response.content, sources)

        return {
            "answer": response.content,
            "sources": sources,
        }
