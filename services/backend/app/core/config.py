"""
全局配置管理 (pydantic-settings)
环境变量优先级: .env > 系统环境变量 > 默认值
"""

from typing import List
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """应用配置"""

    # ── 应用 ──
    APP_NAME: str = "AI-HR 智能招聘系统"
    APP_VERSION: str = "0.1.0"
    CORS_ORIGINS: List[str] = ["http://localhost:8501", "http://127.0.0.1:8501"]

    # ── LLM Provider ──
    DEEPSEEK_API_KEY: str = ""
    DEEPSEEK_BASE_URL: str = "https://api.deepseek.com/v1"
    QWEN_API_KEY: str = ""
    QWEN_BASE_URL: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    FALLBACK_API_KEY: str = ""
    FALLBACK_BASE_URL: str = "https://open.bigmodel.cn/api/paas/v4"

    # ── Paddle OCR ──
    PADDLE_OCR_API_KEY: str = ""

    # ── Embedding (BGE-M3 本地) ──
    BGE_M3_PATH: str = "/home/newnew/code/code/pythonCode/AI_HR/models/bge-m3"

    # ── LangSmith ──
    LANGSMITH_API_KEY: str = ""
    LANGSMITH_PROJECT: str = "recruitment-ai"

    # ── Neo4j ──
    NEO4J_URI: str = "bolt://localhost:7688"
    NEO4J_USER: str = "neo4j"
    NEO4J_PASSWORD: str = "recruit123"

    # ── Milvus ──
    MILVUS_HOST: str = "localhost"
    MILVUS_PORT: int = 19531

    # ── MySQL ──
    MYSQL_HOST: str = "localhost"
    MYSQL_PORT: int = 3307
    MYSQL_USER: str = "root"
    MYSQL_PASSWORD: str = "recruit123"
    MYSQL_DATABASE: str = "recruitment"

    # ── MinIO ──
    MINIO_ENDPOINT: str = "localhost:9000"
    MINIO_ACCESS_KEY: str = "minioadmin"
    MINIO_SECRET_KEY: str = "minioadmin"
    MINIO_BUCKET: str = "resumes"

    # ── Redis ──
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6380

    # ── JWT ──
    JWT_SECRET: str = "change-me-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRATION_HOURS: int = 24

    # ── Circuit Breaker ──
    CB_FAILURE_THRESHOLD: int = 5
    CB_RECOVERY_TIMEOUT: int = 60

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "extra": "allow"}


settings = Settings()
