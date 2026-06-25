"""
BGE-M3 Embedding 模型封装
本地加载，输出 dense(512d子块 + 2048d父块) + sparse 向量
"""

from typing import List, Tuple, Dict
from dataclasses import dataclass
from loguru import logger

from app.core.config import settings


@dataclass
class EmbeddingResult:
    """Embedding 输出"""
    dense_512: List[float]       # 子块 dense (512d)
    dense_2048: List[float]      # 父块 dense (2048d)
    sparse: Dict[int, float]     # sparse 向量 {token_id: weight}


class BGEM3Embedding:
    """BGE-M3 模型封装

    三种输出:
    - dense_512:  512维 dense 向量（子块精确检索）
    - dense_2048: 2048维 dense 向量（父块上下文补全）
    - sparse:     lexical 稀疏向量（关键词召回）
    """

    def __init__(self, model_path: str = None):
        self.model_path = model_path or settings.BGE_M3_PATH
        self._model = None
        self._loaded = False

    def load(self):
        """加载模型到内存"""
        if self._loaded:
            return
        try:
            from sentence_transformers import SentenceTransformer
            logger.info(f"🔄 加载 BGE-M3 模型: {self.model_path}")
            self._model = SentenceTransformer(self.model_path, device="cpu")
            self._loaded = True
            logger.info("✅ BGE-M3 模型加载完成 (sentence-transformers)")
        except Exception as e:
            logger.error(f"❌ BGE-M3 加载失败: {e}，Embedding 功能不可用")
            raise

    def encode(self, texts: List[str], return_dense_512: bool = True,
               return_dense_2048: bool = False, return_sparse: bool = False,
               batch_size: int = 8) -> List[EmbeddingResult]:
        """批量编码文本 (SentenceTransformer 模式)

        BGE-M3 via sentence-transformers outputs 1024-d dense vectors.
        We use the same vector for both child (truncated to 512d) and parent (full 1024d).
        Sparse not available in sentence-transformers mode.
        """
        if not self._loaded:
            self.load()

        vectors = self._model.encode(texts, batch_size=batch_size, show_progress_bar=False)
        results = []
        for vec in vectors:
            v = vec.tolist()
            results.append(EmbeddingResult(
                dense_512=v[:512] if return_dense_512 else [],
                dense_2048=v if return_dense_2048 else [],
                sparse={},  # SentenceTransformer 不支持 sparse
            ))
        return results

    def encode_single(self, text: str, **kwargs) -> EmbeddingResult:
        """编码单条文本"""
        return self.encode([text], **kwargs)[0]

    @property
    def is_loaded(self) -> bool:
        return self._loaded


# 全局单例
_embedding_model: BGEM3Embedding = None


def get_embedding() -> BGEM3Embedding:
    """获取 Embedding 模型单例"""
    global _embedding_model
    if _embedding_model is None:
        _embedding_model = BGEM3Embedding()
    return _embedding_model
