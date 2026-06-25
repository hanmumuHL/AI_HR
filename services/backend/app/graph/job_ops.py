"""
岗位图谱操作
"""

from typing import List, Dict, Any
from app.graph.client import get_neo4j


def add_required_skills(job_id: str, skills: List[Dict[str, Any]]):
    """添加岗位技能要求

    skills: [{name, category?, weight?, mandatory?, min_years?}]
    """
    client = get_neo4j()
    for skill_info in skills:
        query = """
        MATCH (j:Job {id: $job_id})
        MERGE (s:Skill {name: $name})
        ON CREATE SET s.category = $category
        MERGE (j)-[r:REQUIRES_SKILL]->(s)
        SET r.weight = $weight,
            r.mandatory = $mandatory,
            r.min_years = $min_years
        """
        client.run_query(query, {
            "job_id": job_id,
            "name": skill_info.get("name", ""),
            "category": skill_info.get("category", "unknown"),
            "weight": skill_info.get("weight", 1.0),
            "mandatory": skill_info.get("mandatory", False),
            "min_years": skill_info.get("min_years", 0),
        })


def add_required_education(job_id: str, educations: List[Dict[str, Any]]):
    """添加学历要求"""
    client = get_neo4j()
    for edu in educations:
        query = """
        MATCH (j:Job {id: $job_id})
        CREATE (e:Education {
            school: $school,
            major: $major,
            degree: $degree
        })
        CREATE (j)-[:REQUIRES_EDUCATION {degree: $degree}]->(e)
        """
        client.run_query(query, {
            "job_id": job_id,
            "school": edu.get("school", ""),
            "major": edu.get("major", ""),
            "degree": edu.get("degree", ""),
        })


def get_job_graph(job_id: str) -> Dict[str, Any]:
    """获取岗位完整图谱"""
    client = get_neo4j()
    query = """
    MATCH (j:Job {id: $job_id})
    OPTIONAL MATCH (j)-[r1:REQUIRES_SKILL]->(s:Skill)
    OPTIONAL MATCH (j)-[r2:REQUIRES_EDUCATION]->(e:Education)
    RETURN j, collect(distinct {skill: s, rel: r1}) as skills,
              collect(distinct {edu: e, rel: r2}) as educations
    """
    results = client.run_query(query, {"job_id": job_id})
    return results[0] if results else {}
