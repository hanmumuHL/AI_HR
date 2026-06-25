"""
候选人图谱操作
"""

from typing import List, Dict, Any
from app.graph.client import get_neo4j


def add_skills(candidate_id: str, skills: List[Dict[str, Any]]):
    """为候选人添加技能关系

    skills: [{name, category?, level?, years?}]
    """
    client = get_neo4j()
    for skill_info in skills:
        query = """
        MATCH (c:Candidate {id: $candidate_id})
        MERGE (s:Skill {name: $name})
        ON CREATE SET s.category = $category,
                      s.aliases = [$name]
        ON MATCH SET s.category = coalesce(s.category, $category)
        MERGE (c)-[r:HAS_SKILL]->(s)
        SET r.level = $level,
            r.years = $years
        """
        client.run_query(query, {
            "candidate_id": candidate_id,
            "name": skill_info.get("name", ""),
            "category": skill_info.get("category", "unknown"),
            "level": skill_info.get("level", 3),
            "years": skill_info.get("years", 0),
        })


def add_education(candidate_id: str, educations: List[Dict[str, Any]]):
    """添加教育经历"""
    client = get_neo4j()
    for edu in educations:
        query = """
        MATCH (c:Candidate {id: $candidate_id})
        CREATE (e:Education {
            school: $school,
            major: $major,
            degree: $degree,
            start_year: $start_year,
            end_year: $end_year
        })
        CREATE (c)-[:HAS_EDUCATION]->(e)
        """
        client.run_query(query, {
            "candidate_id": candidate_id,
            "school": edu.get("school", ""),
            "major": edu.get("major", ""),
            "degree": edu.get("degree", ""),
            "start_year": edu.get("start_year", 0),
            "end_year": edu.get("end_year", 0),
        })


def add_experiences(candidate_id: str, experiences: List[Dict[str, Any]]):
    """添加工作经历（简化版：company_name 为字符串）"""
    client = get_neo4j()
    for exp in experiences:
        query = """
        MATCH (c:Candidate {id: $candidate_id})
        CREATE (e:Experience {
            company_name: $company_name,
            title: $title,
            start_date: $start_date,
            end_date: $end_date,
            description: $description
        })
        CREATE (c)-[:HAS_EXPERIENCE {
            duration_months: $duration_months,
            role: $role
        }]->(e)
        """
        client.run_query(query, {
            "candidate_id": candidate_id,
            "company_name": exp.get("company_name", ""),
            "title": exp.get("title", ""),
            "start_date": exp.get("start_date", ""),
            "end_date": exp.get("end_date", ""),
            "description": exp.get("description", ""),
            "duration_months": exp.get("duration_months", 0),
            "role": exp.get("role", ""),
        })


def add_projects(candidate_id: str, projects: List[Dict[str, Any]]):
    """添加项目经验"""
    client = get_neo4j()
    for proj in projects:
        query = """
        MATCH (c:Candidate {id: $candidate_id})
        CREATE (p:Project {
            name: $name,
            description: $description,
            tech_stack: $tech_stack,
            role: $role
        })
        CREATE (c)-[:WORKED_ON {role: $role}]->(p)
        """
        client.run_query(query, {
            "candidate_id": candidate_id,
            "name": proj.get("name", ""),
            "description": proj.get("description", ""),
            "tech_stack": proj.get("tech_stack", []),
            "role": proj.get("role", ""),
        })


def get_candidate_graph(candidate_id: str) -> Dict[str, Any]:
    """获取候选人完整图谱（用于可视化）"""
    client = get_neo4j()
    query = """
    MATCH (c:Candidate {id: $candidate_id})
    OPTIONAL MATCH (c)-[r1:HAS_SKILL]->(s:Skill)
    OPTIONAL MATCH (c)-[r2:HAS_EDUCATION]->(e:Education)
    OPTIONAL MATCH (c)-[r3:HAS_EXPERIENCE]->(exp:Experience)
    OPTIONAL MATCH (c)-[r4:WORKED_ON]->(p:Project)
    RETURN c, collect(distinct {skill: s, rel: r1}) as skills,
              collect(distinct {edu: e}) as educations,
              collect(distinct {exp: exp, rel: r3}) as experiences,
              collect(distinct {proj: p, rel: r4}) as projects
    """
    results = client.run_query(query, {"candidate_id": candidate_id})
    return results[0] if results else {}
