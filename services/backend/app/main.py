"""
AI-HR 智能招聘系统 — FastAPI 入口
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from app.core.config import settings
from app.core.langsmith_config import setup_langsmith


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    logger.info(f"🚀 {settings.APP_NAME} v{settings.APP_VERSION} 启动中...")
    setup_langsmith()

    # 初始化数据库连接池
    try:
        from app.core.database import init_db
        await init_db()
    except Exception as e:
        logger.warning(f"⚠️ MySQL 初始化警告: {e}")

    # 初始化 Redis
    try:
        from app.core.cache import init_redis
        await init_redis()
    except Exception as e:
        logger.warning(f"⚠️ Redis 初始化警告: {e}")

    # 预热: LLM Factory
    try:
        from app.core.llm_factory import get_llm_factory
        factory = get_llm_factory()
        logger.info(f"✅ LLM Factory 就绪, 可用 Provider: {list(factory.clients.keys())}")
    except Exception as e:
        logger.warning(f"⚠️ LLM Factory 初始化警告: {e}")

    # 初始化 Milvus Collections
    try:
        from app.rag.milvus_client import get_milvus
        milvus = get_milvus()
        milvus.create_collections()
        logger.info(f"✅ Milvus Collections 就绪")
    except Exception as e:
        logger.warning(f"⚠️ Milvus 初始化警告: {e}")

    # 初始化 Neo4j 索引
    try:
        from app.graph.client import get_neo4j
        neo4j = get_neo4j()
        neo4j.create_indexes()
        logger.info(f"✅ Neo4j 索引就绪")
    except Exception as e:
        logger.warning(f"⚠️ Neo4j 初始化警告: {e}")

    yield

    # 关闭连接
    from app.core.database import close_db
    from app.core.cache import close_redis
    await close_redis()
    await close_db()
    logger.info("🛑 应用关闭")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ══════════════════════════════════════════════════════════
# 健康检查
# ══════════════════════════════════════════════════════════

@app.get("/health")
async def health_check():
    return {"status": "ok", "app": settings.APP_NAME, "version": settings.APP_VERSION}


# ══════════════════════════════════════════════════════════
# 注册路由 (延迟导入避免循环依赖)
# ══════════════════════════════════════════════════════════

from app.api import auth, resume, jd, matching, interview, report, communication, knowledge

app.include_router(auth.router, prefix="/api/auth", tags=["认证"])
app.include_router(resume.router, prefix="/api/resume", tags=["简历"])
app.include_router(jd.router, prefix="/api/jd", tags=["JD"])
app.include_router(matching.router, prefix="/api/matching", tags=["匹配"])
app.include_router(interview.router, prefix="/api/interview", tags=["面试"])
app.include_router(report.router, prefix="/api/report", tags=["报表"])
app.include_router(communication.router, prefix="/api/communication", tags=["沟通"])
app.include_router(knowledge.router, prefix="/api/knowledge", tags=["知识图谱"])
