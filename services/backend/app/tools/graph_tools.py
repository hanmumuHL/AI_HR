"""
知识图谱高级操作工具
"""

from app.graph.client import get_neo4j


def search_by_skill(skill_name: str, limit: int = 20) -> list:
    """按技能搜索候选人"""
    client = get_neo4j()
    query = """
    MATCH (c:Candidate)-[:HAS_SKILL]->(s:Skill)
    WHERE s.name CONTAINS $skill_name
    RETURN c.id AS candidate_id, s.name AS skill
    LIMIT $limit
    """
    return client.run_query(query, {"skill_name": skill_name, "limit": limit})
