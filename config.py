import os

os.environ['HF_ENDPOINT'] = 'https://hf-mirror.com'

from dotenv import load_dotenv

# 尝试从项目根目录和 .vscode/ 加载 .env
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
for env_path in [
    os.path.join(BASE_DIR, "..", "..", ".env"),       # 项目根目录
    os.path.join(BASE_DIR, "..", ".env"),              # .vscode/.env
    os.path.join(BASE_DIR, ".env"),                    # 本地 .env
]:
    env_path = os.path.abspath(env_path)
    if os.path.exists(env_path):
        load_dotenv(env_path)
        break

class Config:
    # API配置
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
    OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.openai-proxy.org/v1")

    # 模型配置
    EMBEDDING_MODEL = "BAAI/bge-large-zh-v1.5"
    LLM_MODEL = "gpt-4"

    # 文本切分
    CHUNK_SIZE = 512
    CHUNK_OVERLAP = 50

    # 检索参数
    TOP_K = 5
    RERANK_TOP_K = 3

    # 对话记忆
    MAX_HISTORY = 6

    # JWT认证
    JWT_SECRET = os.getenv("JWT_SECRET", "mem-qa-jwt-secret-key-change-in-production")
    JWT_ALGORITHM = "HS256"
    JWT_EXPIRY_HOURS = 24

    # 路径
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    VECTOR_STORE_PATH = os.path.join(BASE_DIR, "vector_store")
    DATA_PATH = os.path.join(BASE_DIR, "data")
    DATABASE_PATH = os.path.join(BASE_DIR, "memory.db")

config = Config()
