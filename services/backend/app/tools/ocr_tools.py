"""
OCR 工具: Paddle OCR API 调用封装
"""

import io
from loguru import logger
import httpx

from app.core.config import settings


def ocr_extract_text(file_bytes: bytes, file_name: str) -> str:
    """通过 Paddle OCR API 提取文件文本

    Args:
        file_bytes: 文件二进制内容
        file_name: 文件名

    Returns:
        提取的纯文本
    """
    # 判断文件类型
    if file_name.lower().endswith('.pdf'):
        return _extract_pdf(file_bytes)
    elif file_name.lower().endswith(('.docx', '.doc')):
        return _extract_docx(file_bytes)
    elif file_name.lower().endswith('.txt'):
        return file_bytes.decode('utf-8', errors='replace')
    else:
        return _extract_image(file_bytes)


def _extract_pdf(file_bytes: bytes) -> str:
    """PDF 文本提取

    TODO Phase 1: 对接 Paddle OCR API
    当前降级方案: PyPDF2 直接提取文本
    """
    try:
        from pypdf2 import PdfReader
        reader = PdfReader(io.BytesIO(file_bytes))
        text = ""
        for page in reader.pages:
            text += page.extract_text() or ""
        logger.debug(f"PyPDF2 提取: {len(text)} chars")
        return text.strip()
    except Exception as e:
        logger.error(f"PDF 解析失败: {e}")
        return ""


def _extract_docx(file_bytes: bytes) -> str:
    """DOCX 文本提取"""
    try:
        from docx import Document
        doc = Document(io.BytesIO(file_bytes))
        text = "\n".join(p.text for p in doc.paragraphs)
        logger.debug(f"python-docx 提取: {len(text)} chars")
        return text.strip()
    except Exception as e:
        logger.error(f"DOCX 解析失败: {e}")
        return ""


def _extract_image(file_bytes: bytes) -> str:
    """图片 OCR (TODO: Paddle OCR API)"""
    logger.warning("图片 OCR 暂未实现")
    return ""
