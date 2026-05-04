# MemQA · 企业知识库智能问答系统

基于 **FastAPI + LangChain + Chroma + GPT-4** 的企业级 RAG 知识库系统，支持**多用户隔离**和**对话记忆**。

![Python](https://img.shields.io/badge/Python-3.11-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.135-green)
![LangChain](https://img.shields.io/badge/LangChain-1.2-orange)

---

## 功能特性

- **多用户认证** — JWT 登录注册，不同用户数据完全隔离
- **对话记忆** — 每个会话自动保存历史，长对话只取最近 N 轮
- **智能问答** — RAG 流水线：向量检索 → 重排序 → LLM 生成
- **来源追溯** — 每个回答标注引用文档片段
- **文档管理** — 支持 PDF / Word / TXT 三种格式上传
- **一键建库** — 上传文档后自动切片、向量化
- **现代 UI** — 响应式 SPA 界面，支持移动端

## 技术栈

| 层 | 技术 |
|---|---|
| 后端框架 | FastAPI + Uvicorn |
| 向量库 | Chroma + BGE-large-zh-v1.5 |
| 重排序 | BGE-reranker-large (CrossEncoder) |
| 语言模型 | GPT-4 |
| 数据库 | SQLite (WAL 模式) |
| 认证 | JWT (bcrypt + python-jose) |
| 前端 | 原生 HTML/CSS/JS + Bootstrap 5 |
| 文档处理 | LangChain RecursiveCharacterTextSplitter |

## 快速开始

### 环境要求

- Python 3.10+
- OpenAI API Key（或兼容接口）

### 安装

```bash
# 克隆仓库
git clone <your-repo-url>
cd mem_qa

# 安装依赖
pip install -r requirements.txt

# 或手动安装核心包
pip install fastapi uvicorn langchain langchain-openai langchain-chroma \
            langchain-huggingface langchain-text-splitters chromadb \
            sentence-transformers python-dotenv python-jose bcrypt \
            python-multipart requests beautifulsoup4 python-docx pypdf
```

### 配置

在项目根目录创建 `.env` 文件：

```env
OPENAI_API_KEY="sk-your-key-here"
OPENAI_BASE_URL="https://api.openai.com/v1"
```

> **中国用户**可使用代理或国内镜像：
> ```
> OPENAI_BASE_URL="https://api.openai-proxy.org/v1"
> ```

### 启动

```bash
python api.py
```

浏览器打开 [http://localhost:8765](http://localhost:8765)

## 使用流程

1. **注册账号** — 进入首页注册新用户
2. **上传文档** — 点击左侧"知识库"按钮，上传 PDF/Word/TXT
3. **重建索引** — 上传后点击"重建知识库"
4. **开始提问** — 新建对话，输入问题即可获得带来源的回答

## API 文档

启动后访问 [http://localhost:8765/docs](http://localhost:8765/docs) 查看 Swagger 文档。

| 方法 | 路径 | 鉴权 | 说明 |
|------|------|------|------|
| POST | `/api/auth/register` | ❌ | 注册 `{username, password}` |
| POST | `/api/auth/login` | ❌ | 登录，返回 JWT token |
| GET | `/api/conversations` | ✅ | 获取当前用户的会话列表 |
| POST | `/api/conversations` | ✅ | 新建会话 `{title}` |
| DELETE | `/api/conversations/{id}` | ✅ | 删除会话 |
| GET | `/api/conversations/{id}/messages` | ✅ | 获取会话消息历史 |
| POST | `/api/ask` | ✅ | 提问 `{question, conversation_id}` |
| POST | `/api/kb/upload` | ✅ | 上传文档（multipart） |
| POST | `/api/kb/build` | ✅ | 重建知识库向量索引 |
| GET | `/api/kb/stats` | ✅ | 知识库统计 |

> 鉴权方式：`Authorization: Bearer <token>`

## 项目结构

```
mem_qa/
├── api.py              # FastAPI 主应用 + 路由
├── config.py           # 全局配置
├── database.py         # SQLite 数据库操作
├── auth.py             # JWT 认证模块
├── rag_chain.py        # RAG 流水线 + 对话记忆
├── vector_store.py     # Chroma 向量库管理
├── document_loader.py  # 文档加载与切片
├── reranker.py         # BGE 重排序
├── static/
│   ├── index.html      # 前端 SPA 页面
│   └── app.js          # 前端交互逻辑
├── data/               # 文档存放目录
├── vector_store/       # Chroma 向量库文件
├── memory.db           # SQLite 数据库文件
└── requirements.txt    # 依赖清单
```

## 架构说明

### RAG 流程

```
用户提问
  ↓
加载最近 N 条对话历史
  ↓
Chroma 向量检索 (Top-5)
  ↓
BGE-reranker 精排 (Top-3) ← 后台异步加载，不影响启动
  ↓
构建 Prompt = 系统指令 + 历史 + 上下文 + 问题
  ↓
GPT-4 生成回答
  ↓
保存 Q&A 到 SQLite + 返回前端
```

### 用户隔离

- JWT token 携带 `user_id`，所有接口通过 `get_current_user` 中间件解析
- 会话和消息表均带 `user_id` 外键，查询时强制过滤
- 知识库（向量库）目前全局共享，可按需扩展为按用户隔离

## 自定义配置

编辑 `config.py` 可调整：

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `EMBEDDING_MODEL` | BAAI/bge-large-zh-v1.5 | 文本嵌入模型 |
| `LLM_MODEL` | gpt-4 | 语言模型 |
| `CHUNK_SIZE` | 512 | 文档切片大小 |
| `TOP_K` | 5 | 检索返回数量 |
| `RERANK_TOP_K` | 3 | 重排序后保留数量 |
| `MAX_HISTORY` | 6 | 注入 prompt 的历史轮数 |
| `JWT_EXPIRY_HOURS` | 24 | Token 过期时间 |

## License

MIT
