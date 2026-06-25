FROM python:3.11-slim

WORKDIR /app

# 系统依赖
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Python 依赖
COPY pyproject.toml .
RUN pip install --no-cache-dir -e ".[dev]" \
    || pip install --no-cache-dir \
        fastapi uvicorn[standard] pydantic pydantic-settings \
        python-jose[cryptography] passlib[bcrypt] python-multipart \
        httpx redis sqlalchemy[asyncio] asyncmy \
        neo4j pymilvus \
        langchain langchain-openai langsmith \
        sentence-transformers \
        pypdf2 python-docx minio loguru tenacity

COPY . .

# BGE-M3 模型通过 volume 挂载: /app/models/

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
