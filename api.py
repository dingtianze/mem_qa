import os
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, UploadFile, File, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import uvicorn

from config import config
from database import init_db, create_user, get_user_by_username, \
    create_conversation, get_conversations, get_conversation, \
    delete_conversation, get_messages
from auth import hash_password, verify_password, create_access_token, get_current_user
from document_loader import DocumentLoader
from vector_store import VectorStoreManager
from reranker import Reranker
from rag_chain import RAGChain

# 全局状态
rag = None
vsm = None
reranker = None
kb_lock = threading.Lock()


def _load_reranker():
    global reranker, rag
    try:
        print("[后台] 开始加载重排序模型 ...")
        reranker = Reranker()
        rag.reranker = reranker  # 挂载到 RAG 链
        print("[后台] 重排序模型加载成功")
    except Exception as e:
        print(f"[后台] 重排序模型加载失败: {e}")
        reranker = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global rag, vsm
    print("[启动] 初始化系统...")

    init_db()
    print("[启动] 数据库初始化完成")

    vsm = VectorStoreManager()
    if os.path.exists(os.path.join(config.VECTOR_STORE_PATH, "chroma.sqlite3")):
        vsm.load_store()
        print("[启动] 向量库加载成功")
    else:
        print("[启动] 向量库不存在，请先上传文档并重建")

    # 后台加载重排序模型，不阻塞启动
    t = threading.Thread(target=_load_reranker, daemon=True)
    t.start()

    rag = RAGChain(vsm, None)
    print("[启动] 系统启动完成 (重排序模型后台加载中)")
    yield


app = FastAPI(title="企业知识库智能问答系统", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── 数据模型 ──

class RegisterRequest(BaseModel):
    username: str
    password: str

class LoginRequest(BaseModel):
    username: str
    password: str

class CreateConversationRequest(BaseModel):
    title: str = "新对话"

class AskRequest(BaseModel):
    question: str
    conversation_id: int


# ── 认证接口 ──

@app.post("/api/auth/register")
async def register(req: RegisterRequest):
    if len(req.username) < 2 or len(req.password) < 4:
        raise HTTPException(status_code=400, detail="用户名至少2位，密码至少4位")
    existing = get_user_by_username(req.username)
    if existing:
        raise HTTPException(status_code=400, detail="用户名已存在")
    user = create_user(req.username, hash_password(req.password))
    token = create_access_token({"sub": str(user["id"]), "username": user["username"]})
    return {"id": user["id"], "username": user["username"], "access_token": token, "token_type": "bearer"}

@app.post("/api/auth/login")
async def login(req: LoginRequest):
    user = get_user_by_username(req.username)
    if not user or not verify_password(req.password, user["hashed_password"]):
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    token = create_access_token({"sub": str(user["id"]), "username": user["username"]})
    return {"id": user["id"], "username": user["username"], "access_token": token, "token_type": "bearer"}


# ── 会话管理接口 ──

@app.get("/api/conversations")
async def list_conversations(user: dict = Depends(get_current_user)):
    return get_conversations(user["id"])

@app.post("/api/conversations")
async def new_conversation(req: CreateConversationRequest, user: dict = Depends(get_current_user)):
    return create_conversation(user["id"], req.title)

@app.delete("/api/conversations/{conv_id}")
async def remove_conversation(conv_id: int, user: dict = Depends(get_current_user)):
    ok = delete_conversation(conv_id, user["id"])
    if not ok:
        raise HTTPException(status_code=404, detail="会话不存在")
    return {"status": "deleted"}

@app.get("/api/conversations/{conv_id}/messages")
async def list_messages(conv_id: int, user: dict = Depends(get_current_user)):
    conv = get_conversation(conv_id, user["id"])
    if not conv:
        raise HTTPException(status_code=404, detail="会话不存在")
    return get_messages(conv_id)


# ── 问答接口 ──

@app.post("/api/ask")
async def ask(req: AskRequest, user: dict = Depends(get_current_user)):
    global rag
    conv = get_conversation(req.conversation_id, user["id"])
    if not conv:
        raise HTTPException(status_code=404, detail="会话不存在")
    if not rag:
        raise HTTPException(status_code=503, detail="系统未就绪")
    try:
        result = rag.LCEL_chain(req.question, req.conversation_id)
        if conv["title"] == "新对话":
            title = req.question[:30] + ("..." if len(req.question) > 30 else "")
            from database import get_db
            with get_db() as db:
                db.execute("UPDATE conversations SET title = ? WHERE id = ?",
                           (title, req.conversation_id))
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── 知识库管理接口 ──

@app.post("/api/kb/upload")
async def upload_document(file: UploadFile = File(...), user: dict = Depends(get_current_user)):
    file_path = os.path.join(config.DATA_PATH, file.filename)
    os.makedirs(config.DATA_PATH, exist_ok=True)
    content = await file.read()
    with open(file_path, "wb") as f:
        f.write(content)

    try:
        loader = DocumentLoader()
        chunks = loader.load_single_file(file_path)
        with kb_lock:
            vsm.add_documents(chunks)
        return {"status": "success", "filename": file.filename, "chunks": len(chunks)}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"文档处理失败: {str(e)}")

@app.post("/api/kb/build")
async def rebuild_kb(user: dict = Depends(get_current_user)):
    global vsm
    try:
        loader = DocumentLoader()
        chunks = loader.load_folder(config.DATA_PATH)
        if not chunks:
            raise HTTPException(status_code=400, detail="data 目录下没有可处理的文档")
        with kb_lock:
            vsm.create_store(chunks)
        return {"status": "success", "document_count": len(chunks)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/kb/stats")
async def kb_stats(user: dict = Depends(get_current_user)):
    if not vsm or not vsm.vector_store:
        return {"chunk_count": 0}
    try:
        count = vsm.vector_store._collection.count()
        return {"chunk_count": count}
    except Exception:
        return {"chunk_count": 0}


# ── 静态文件 ──

from fastapi.responses import FileResponse

static_dir = os.path.join(os.path.dirname(__file__), "static")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

    @app.get("/")
    async def serve_index():
        return FileResponse(os.path.join(static_dir, "index.html"))

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        file_path = os.path.join(static_dir, full_path)
        if os.path.exists(file_path) and os.path.isfile(file_path):
            return FileResponse(file_path)
        return FileResponse(os.path.join(static_dir, "index.html"))


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8765)
