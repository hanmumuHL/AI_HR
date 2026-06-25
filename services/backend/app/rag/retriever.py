"""
检索器 — 组合 Embedding + Milvus 的混合检索 Pipeline
"""

from typing import List, Optional
from loguru import logger

from app.rag.embedding import get_embedding, BGEM3Embedding
from app.rag.milvus_client import get_milvus, MilvusClient, SearchResult


class Retriever:
    """混合检索器

    流程:
    1. 查询文本 → BGE-M3 encode (512d dense + sparse)
    2. Milvus hr_chunks 混合检索 → Top-N 子块
    3. parent_id 回查 hr_parents → 获取完整上下文
    """

    def __init__(self):
        self.embedding: BGEM3Embedding = get_embedding()
        self.milvus: MilvusClient = get_milvus()

    def search(
        self,
        query: str,
        top_k: int = 100,
        source_type: Optional[str] = None,
        return_parent_texts: bool = True,
    ) -> List[dict]:
        """执行混合检索

        Args:
            query: 查询文本（职位描述 或 简历摘要）
            top_k: 粗筛 Top-K
            source_type: "resume" | "jd" | None(两者都搜)
            return_parent_texts: 是否回查父块完整文本

        Returns:
            [{id, parent_id, text, score, source_type, source_id, parent_text?}]
        """
        # Step 1: 编码查询
        emb = self.embedding.encode_single(query)

        # Step 2: Milvus 混合检索
        results = self.milvus.search(
            dense_vector=emb.dense_512,
            sparse_vector=emb.sparse if emb.sparse else None,
            top_k=top_k,
            source_type=source_type,
        )

        if not results:
            return []

        # Step 3: 回查父块完整上下文
        output = []
        if return_parent_texts:
            parent_ids = list(set(r.parent_id for r in results))
            parent_texts = self.milvus.get_parent_texts(parent_ids)
        else:
            parent_texts = {}

        seen = set()
        for r in results:
            # 按 parent_id 去重，保留最高分
            if r.parent_id in seen:
                continue
            seen.add(r.parent_id)
            output.append({
                "id": r.id,
                "parent_id": r.parent_id,
                "text": r.text,
                "score": r.score,
                "source_type": r.source_type,
                "source_id": r.source_id,
                "parent_text": parent_texts.get(r.parent_id, ""),
            })

        logger.debug(f"检索完成: query='{query[:50]}...', top_k={top_k}, results={len(output)}")
        return output

    def search_similar_candidates(
        self, job_description: str, top_k: int = 100
    ) -> List[dict]:
        """给定 JD，检索相似候选人"""
        return self.search(
            query=job_description,
            top_k=top_k,
            source_type="resume",
        )

    def search_similar_jobs(
        self, resume_text: str, top_k: int = 50
    ) -> List[dict]:
        """给定简历，检索相似岗位"""
        return self.search(
            query=resume_text,
            top_k=top_k,
            source_type="jd",
        )


# 全局单例
_retriever: Retriever = None


def get_retriever() -> Retriever:
    global _retriever
    if _retriever is None:
        _retriever = Retriever()
    return _retriever
