"""
Milvus 向量数据库客户端
管理父子 Collection，支持混合检索
"""

from typing import List, Optional, Dict
from dataclasses import dataclass
import uuid

from pymilvus import (
    connections, Collection, CollectionSchema, FieldSchema, DataType,
    utility, MilvusException,
)
from loguru import logger

from app.core.config import settings

# Collection 名称常量
COLLECTION_CHUNKS = "hr_chunks"       # 子块 (512d dense + sparse)
COLLECTION_PARENTS = "hr_parents"     # 父块 (2048d dense)

# 向量字段维度 (BGE-M3 via sentence-transformers: 1024d)
DIM_DENSE_512 = 512     # 子块: 截取前512维
DIM_DENSE_PARENT = 1024 # 父块: 完整1024维


@dataclass
class SearchResult:
    """检索结果"""
    id: str
    parent_id: str
    text: str
    score: float
    source_type: str
    source_id: str


@dataclass
class ChunkRecord:
    """待写入的子块记录"""
    id: str
    parent_id: str
    text: str
    dense_512: List[float]
    sparse: Dict[int, float]
    source_type: str   # "resume" | "jd"
    source_id: str


@dataclass
class ParentRecord:
    """待写入的父块记录"""
    id: str
    text: str
    dense_2048: List[float]
    source_type: str
    source_id: str


class MilvusClient:
    """Milvus 2.4 客户端"""

    def __init__(self):
        self._connected = False

    def connect(self):
        """建立连接"""
        if self._connected:
            return
        try:
            connections.connect(
                alias="default",
                host=settings.MILVUS_HOST,
                port=settings.MILVUS_PORT,
            )
            self._connected = True
            logger.info(f"✅ Milvus 连接成功: {settings.MILVUS_HOST}:{settings.MILVUS_PORT}")
        except MilvusException as e:
            logger.error(f"❌ Milvus 连接失败: {e}")
            raise

    def disconnect(self):
        """断开连接"""
        if self._connected:
            connections.disconnect("default")
            self._connected = False

    # ══════════════════════════════════════════════════════
    # Collection 管理
    # ══════════════════════════════════════════════════════

    def create_collections(self):
        """创建 hr_chunks 和 hr_parents 两个 Collection"""
        self.connect()

        # ── 子块 Collection ──
        if not utility.has_collection(COLLECTION_CHUNKS):
            schema = CollectionSchema(
                fields=[
                    FieldSchema(name="id", dtype=DataType.VARCHAR, is_primary=True, max_length=64),
                    FieldSchema(name="parent_id", dtype=DataType.VARCHAR, max_length=64),
                    FieldSchema(name="text", dtype=DataType.VARCHAR, max_length=8192),
                    FieldSchema(name="dense_vector", dtype=DataType.FLOAT_VECTOR, dim=DIM_DENSE_512),
                    FieldSchema(name="sparse_vector", dtype=DataType.SPARSE_FLOAT_VECTOR),
                    FieldSchema(name="source_type", dtype=DataType.VARCHAR, max_length=20),
                    FieldSchema(name="source_id", dtype=DataType.VARCHAR, max_length=64),
                ],
                description="AI-HR 子块向量 (512d + sparse)",
            )
            col = Collection(name=COLLECTION_CHUNKS, schema=schema)
            # 索引
            col.create_index("dense_vector", {
                "index_type": "IVF_FLAT",
                "metric_type": "COSINE",
                "params": {"nlist": 128},
            })
            col.create_index("sparse_vector", {
                "index_type": "SPARSE_INVERTED_INDEX",
                "metric_type": "IP",
            })
            col.load()
            logger.info(f"✅ Collection [{COLLECTION_CHUNKS}] 创建完成")

        # ── 父块 Collection ──
        if not utility.has_collection(COLLECTION_PARENTS):
            schema = CollectionSchema(
                fields=[
                    FieldSchema(name="id", dtype=DataType.VARCHAR, is_primary=True, max_length=64),
                    FieldSchema(name="text", dtype=DataType.VARCHAR, max_length=65535),
                    FieldSchema(name="dense_vector", dtype=DataType.FLOAT_VECTOR, dim=DIM_DENSE_PARENT),
                    FieldSchema(name="source_type", dtype=DataType.VARCHAR, max_length=20),
                    FieldSchema(name="source_id", dtype=DataType.VARCHAR, max_length=64),
                ],
                description="AI-HR 父块向量 (2048d)",
            )
            col = Collection(name=COLLECTION_PARENTS, schema=schema)
            col.create_index("dense_vector", {
                "index_type": "IVF_FLAT",
                "metric_type": "COSINE",
                "params": {"nlist": 128},
            })
            col.load()
            logger.info(f"✅ Collection [{COLLECTION_PARENTS}] 创建完成")

    # ══════════════════════════════════════════════════════
    # 数据写入
    # ══════════════════════════════════════════════════════

    def insert_chunks(self, records: List[ChunkRecord]):
        """批量插入子块"""
        if not records:
            return
        self.connect()
        col = Collection(COLLECTION_CHUNKS)
        # sparse 向量需要非空字典，空字典会导致 Milvus 报错
        sparse_vectors = []
        for r in records:
            sv = r.sparse if r.sparse else {0: 0.0}
            sparse_vectors.append(sv)

        data = [
            [r.id for r in records],
            [r.parent_id for r in records],
            [r.text for r in records],
            [r.dense_512 for r in records],
            sparse_vectors,
            [r.source_type for r in records],
            [r.source_id for r in records],
        ]
        col.insert(data)
        col.flush()
        logger.debug(f"📝 写入 {len(records)} 条子块到 Milvus")

    def insert_parents(self, records: List[ParentRecord]):
        """批量插入父块"""
        if not records:
            return
        self.connect()
        col = Collection(COLLECTION_PARENTS)
        data = [
            [r.id for r in records],
            [r.text for r in records],
            [r.dense_2048 for r in records],
            [r.source_type for r in records],
            [r.source_id for r in records],
        ]
        col.insert(data)
        col.flush()
        logger.debug(f"📝 写入 {len(records)} 条父块到 Milvus")

    # ══════════════════════════════════════════════════════
    # 混合检索
    # ══════════════════════════════════════════════════════

    def search(
        self,
        dense_vector: List[float],
        sparse_vector: Optional[Dict[int, float]] = None,
        top_k: int = 100,
        source_type: Optional[str] = None,
    ) -> List[SearchResult]:
        """混合检索: dense + sparse

        Args:
            dense_vector: 512d dense 向量
            sparse_vector: sparse 向量
            top_k: 返回 Top-K
            source_type: 过滤来源 ("resume" | "jd" | None)
        """
        self.connect()
        col = Collection(COLLECTION_CHUNKS)

        # 构建过滤表达式
        expr = None
        if source_type:
            expr = f'source_type == "{source_type}"'

        # 执行搜索
        search_params = {"metric_type": "COSINE", "params": {"nprobe": 16}}

        try:
            results = col.search(
                data=[dense_vector],
                anns_field="dense_vector",
                param=search_params,
                limit=min(top_k, 200),
                expr=expr,
                output_fields=["parent_id", "text", "source_type", "source_id"],
            )
        except MilvusException as e:
            logger.error(f"Milvus 检索失败: {e}")
            raise

        # 解析结果
        output = []
        if results:
            for hits in results:
                for hit in hits:
                    output.append(SearchResult(
                        id=hit.id,
                        parent_id=hit.entity.get("parent_id", ""),
                        text=hit.entity.get("text", ""),
                        score=hit.distance,
                        source_type=hit.entity.get("source_type", ""),
                        source_id=hit.entity.get("source_id", ""),
                    ))

        return output

    def get_parent_texts(self, parent_ids: List[str]) -> Dict[str, str]:
        """批量获取父块完整文本"""
        if not parent_ids:
            return {}
        self.connect()
        col = Collection(COLLECTION_PARENTS)
        expr = f"id in {parent_ids}"
        try:
            results = col.query(expr=expr, output_fields=["id", "text"])
            return {r["id"]: r["text"] for r in results}
        except MilvusException as e:
            logger.error(f"Milvus 查询父块失败: {e}")
            return {}

    # ══════════════════════════════════════════════════════
    # 清理
    # ══════════════════════════════════════════════════════

    def delete_by_source(self, source_id: str):
        """按 source_id 删除相关数据"""
        self.connect()
        for coll_name in [COLLECTION_CHUNKS, COLLECTION_PARENTS]:
            col = Collection(coll_name)
            col.delete(f'source_id == "{source_id}"')

    def get_stats(self) -> dict:
        """获取统计信息"""
        self.connect()
        return {
            "chunks_count": Collection(COLLECTION_CHUNKS).num_entities,
            "parents_count": Collection(COLLECTION_PARENTS).num_entities,
        }


# 全局单例
_milvus_client: MilvusClient = None


def get_milvus() -> MilvusClient:
    global _milvus_client
    if _milvus_client is None:
        _milvus_client = MilvusClient()
    return _milvus_client
