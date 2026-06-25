"""
文本 Chunk 切分
父块: 自然段落切分 (2048d embedding)
子块: 滑动窗口 token 切分 (512d + sparse embedding)
"""

import uuid
from typing import List, Tuple
from dataclasses import dataclass


@dataclass
class Chunk:
    id: str
    parent_id: str
    text: str
    source_type: str
    source_id: str


def chunk_text(
    text: str,
    source_type: str,
    source_id: str,
    parent_chunk_size: int = 2048,
    child_chunk_size: int = 512,
    child_overlap: int = 128,
) -> Tuple[List[Chunk], Chunk]:
    """将文本切分为父块和子块

    Args:
        text: 原始文本
        source_type: "resume" | "jd"
        source_id: candidate_id | job_id
        parent_chunk_size: 父块最大字符数
        child_chunk_size: 子块最大字符数
        child_overlap: 子块重叠字符数

    Returns:
        (child_chunks, parent_chunk)
    """
    # ── 父块: 截取前 parent_chunk_size 字符 ──
    parent_id = uuid.uuid4().hex[:16]
    parent_text = text[:parent_chunk_size]
    parent = Chunk(
        id=parent_id,
        parent_id=parent_id,
        text=parent_text,
        source_type=source_type,
        source_id=source_id,
    )

    # ── 子块: 滑动窗口切分 ──
    children: List[Chunk] = []
    if len(text) <= child_chunk_size:
        children.append(Chunk(
            id=uuid.uuid4().hex[:16],
            parent_id=parent_id,
            text=text,
            source_type=source_type,
            source_id=source_id,
        ))
    else:
        # 按段落优先切分，尽可能保持语义完整性
        paragraphs = text.split("\n\n")
        current = ""
        for para in paragraphs:
            if len(current) + len(para) <= child_chunk_size:
                current += para + "\n\n"
            else:
                if current.strip():
                    children.append(Chunk(
                        id=uuid.uuid4().hex[:16],
                        parent_id=parent_id,
                        text=current.strip(),
                        source_type=source_type,
                        source_id=source_id,
                    ))
                current = para + "\n\n"

                # 如果单个段落超长，按滑动窗口再切
                while len(current) > child_chunk_size:
                    chunk_text_part = current[:child_chunk_size]
                    children.append(Chunk(
                        id=uuid.uuid4().hex[:16],
                        parent_id=parent_id,
                        text=chunk_text_part.strip(),
                        source_type=source_type,
                        source_id=source_id,
                    ))
                    current = current[child_chunk_size - child_overlap:]

        if current.strip():
            children.append(Chunk(
                id=uuid.uuid4().hex[:16],
                parent_id=parent_id,
                text=current.strip(),
                source_type=source_type,
                source_id=source_id,
            ))

    return children, parent
