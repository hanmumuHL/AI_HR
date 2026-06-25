"""
Neo4j 知识图谱客户端
"""

from typing import List, Dict, Any, Optional
from neo4j import GraphDatabase, Driver
from loguru import logger

from app.core.config import settings


class Neo4jClient:
    """Neo4j 图数据库客户端"""

    def __init__(self):
        self._driver: Optional[Driver] = None

    def connect(self):
        """建立连接"""
        if self._driver:
            return
        try:
            self._driver = GraphDatabase.driver(
                settings.NEO4J_URI,
                auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD),
                max_connection_lifetime=3600,
            )
            self._driver.verify_connectivity()
            logger.info(f"✅ Neo4j 连接成功: {settings.NEO4J_URI}")
        except Exception as e:
            logger.error(f"❌ Neo4j 连接失败: {e}")
            raise

    def close(self):
        """关闭连接"""
        if self._driver:
            self._driver.close()
            self._driver = None

    def run_query(self, query: str, params: dict = None) -> List[Dict[str, Any]]:
        """执行 Cypher 查询并返回结果"""
        self.connect()
        with self._driver.session() as session:
            result = session.run(query, params or {})
            return [dict(record) for record in result]

    # ══════════════════════════════════════════════════════
    # 索引与约束
    # ══════════════════════════════════════════════════════

    def create_indexes(self):
        """创建索引和约束"""
        queries = [
            "CREATE CONSTRAINT IF NOT EXISTS FOR (c:Candidate) REQUIRE c.id IS UNIQUE",
            "CREATE CONSTRAINT IF NOT EXISTS FOR (j:Job) REQUIRE j.id IS UNIQUE",
            "CREATE CONSTRAINT IF NOT EXISTS FOR (s:Skill) REQUIRE s.name IS UNIQUE",
            "CREATE INDEX IF NOT EXISTS FOR (c:Candidate) ON (c.embedding_id)",
            "CREATE INDEX IF NOT EXISTS FOR (j:Job) ON (j.embedding_id)",
        ]
        for q in queries:
            try:
                self.run_query(q)
            except Exception as e:
                logger.warning(f"创建索引警告: {e}")
        logger.info("✅ Neo4j 索引创建完成")

    # ══════════════════════════════════════════════════════
    # 候选人与岗位操作 (详见 candidate_ops.py, job_ops.py)
    # ══════════════════════════════════════════════════════

    def upsert_candidate(self, candidate_id: str, embedding_id: str = "") -> bool:
        """创建/更新候选人节点"""
        query = """
        MERGE (c:Candidate {id: $candidate_id})
        SET c.embedding_id = $embedding_id, c.updated_at = datetime()
        RETURN c
        """
        result = self.run_query(query, {
            "candidate_id": candidate_id,
            "embedding_id": embedding_id,
        })
        return len(result) > 0

    def upsert_job(self, job_id: str, embedding_id: str = "") -> bool:
        """创建/更新岗位节点"""
        query = """
        MERGE (j:Job {id: $job_id})
        SET j.embedding_id = $embedding_id, j.updated_at = datetime()
        RETURN j
        """
        result = self.run_query(query, {
            "job_id": job_id,
            "embedding_id": embedding_id,
        })
        return len(result) > 0

    def delete_candidate(self, candidate_id: str):
        """删除候选人及其关系"""
        query = """
        MATCH (c:Candidate {id: $candidate_id})
        DETACH DELETE c
        """
        self.run_query(query, {"candidate_id": candidate_id})

    def delete_job(self, job_id: str):
        """删除岗位及其关系"""
        query = """
        MATCH (j:Job {id: $job_id})
        DETACH DELETE j
        """
        self.run_query(query, {"job_id": job_id})


# 全局单例
_neo4j_client: Neo4jClient = None


def get_neo4j() -> Neo4jClient:
    global _neo4j_client
    if _neo4j_client is None:
        _neo4j_client = Neo4jClient()
    return _neo4j_client
