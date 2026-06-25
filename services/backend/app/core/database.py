"""
MySQL 异步连接层
SQLAlchemy 2.0 async + asyncmy 驱动
"""

from typing import Optional, List, Dict, Any
from contextlib import asynccontextmanager
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy import text
from loguru import logger

from app.core.config import settings

# 构建连接 URL
DATABASE_URL = (
    f"mysql+asyncmy://{settings.MYSQL_USER}:{settings.MYSQL_PASSWORD}"
    f"@{settings.MYSQL_HOST}:{settings.MYSQL_PORT}/{settings.MYSQL_DATABASE}"
    f"?charset=utf8mb4"
)

# 引擎 + 会话工厂
engine = create_async_engine(
    DATABASE_URL,
    echo=False,
    pool_size=5,
    max_overflow=10,
    pool_pre_ping=True,
    pool_recycle=3600,
)

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def init_db():
    """应用启动时初始化数据库连接"""
    try:
        async with engine.begin() as conn:
            await conn.execute(text("SELECT 1"))
        logger.info("✅ MySQL 连接池初始化成功")
    except Exception as e:
        logger.error(f"❌ MySQL 连接失败: {e}")
        raise


async def close_db():
    """应用关闭时释放连接池"""
    await engine.dispose()
    logger.info("🛑 MySQL 连接池已释放")


@asynccontextmanager
async def get_session():
    """获取数据库会话（上下文管理器）"""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def execute(sql: str, params: dict = None) -> int:
    """执行写操作，返回影响行数"""
    async with get_session() as session:
        result = await session.execute(text(sql), params or {})
        return result.rowcount


async def fetch_one(sql: str, params: dict = None) -> Optional[Dict[str, Any]]:
    """查询单条记录"""
    async with get_session() as session:
        result = await session.execute(text(sql), params or {})
        row = result.fetchone()
        return dict(row._mapping) if row else None


async def fetch_all(sql: str, params: dict = None) -> List[Dict[str, Any]]:
    """查询多条记录"""
    async with get_session() as session:
        result = await session.execute(text(sql), params or {})
        return [dict(row._mapping) for row in result.fetchall()]


async def insert_and_get_id(sql: str, params: dict = None) -> str:
    """执行插入并返回最后插入的 ID"""
    async with get_session() as session:
        result = await session.execute(text(sql), params or {})
        row = result.fetchone()
        return str(row[0]) if row else ""
