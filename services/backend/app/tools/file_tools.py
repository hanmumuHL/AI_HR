"""
MinIO 文件存储工具
"""

from loguru import logger
from app.core.config import settings


async def upload_to_minio(file_bytes: bytes, file_name: str) -> str:
    """上传文件到 MinIO (TODO Phase 1)

    Returns:
        MinIO 文件路径
    """
    logger.debug(f"上传文件到 MinIO: {file_name}")
    # TODO: MinIO async upload
    return f"/resumes/{file_name}"
