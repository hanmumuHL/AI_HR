"""
GDS 图算法 — Phase 1: 仅 Node Similarity
"""

from loguru import logger
from app.graph.client import get_neo4j


def compute_skill_similarity(similarity_cutoff: float = 0.3) -> int:
    """计算技能之间的关联度 (GDS Node Similarity)

    基于候选人技能共现关系计算技能相似度，
    结果写入 (s1)-[:RELATED_TO {similarity}]->(s2)

    Args:
        similarity_cutoff: 相似度截断阈值

    Returns:
        写入的关系数量
    """
    client = get_neo4j()
    logger.info(f"🔄 开始计算技能相似度 (cutoff={similarity_cutoff})...")

    try:
        # 1. 投影图
        client.run_query("""
        CALL gds.graph.exists('skill-graph') YIELD exists
        WITH exists WHERE exists
        CALL gds.graph.drop('skill-graph') YIELD graphName
        RETURN graphName
        """)
        logger.debug("清理旧图投影")

        client.run_query("""
        CALL gds.graph.project(
            'skill-graph',
            ['Candidate', 'Skill'],
            { HAS_SKILL: { orientation: 'UNDIRECTED' } }
        )
        """)

        # 2. 运行 Node Similarity
        result = client.run_query("""
        CALL gds.nodeSimilarity.stream('skill-graph', {
            similarityCutoff: $cutoff,
            degreeCutoff: 1,
            topK: 10
        })
        YIELD node1, node2, similarity
        WHERE gds.util.asNode(node1).labels[0] = 'Skill'
          AND gds.util.asNode(node2).labels[0] = 'Skill'
        RETURN gds.util.asNode(node1).name AS skill1,
               gds.util.asNode(node2).name AS skill2,
               similarity
        """, {"cutoff": similarity_cutoff})

        # 3. 写入关系
        count = 0
        for r in result:
            client.run_query("""
            MATCH (s1:Skill {name: $name1})
            MATCH (s2:Skill {name: $name2})
            MERGE (s1)-[rel:RELATED_TO]->(s2)
            SET rel.similarity = $similarity
            """, {
                "name1": r["skill1"],
                "name2": r["skill2"],
                "similarity": r["similarity"],
            })
            count += 1

        # 4. 清理投影
        client.run_query("CALL gds.graph.drop('skill-graph')")

        logger.info(f"✅ 技能相似度计算完成: {count} 条关联")
        return count

    except Exception as e:
        logger.error(f"❌ 技能相似度计算失败: {e}")
        try:
            client.run_query("CALL gds.graph.drop('skill-graph', false)")
        except Exception:
            pass
        raise
