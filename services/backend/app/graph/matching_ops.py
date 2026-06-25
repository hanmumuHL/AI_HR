"""
人岗匹配 — Neo4j 图路径精排

三步匹配的 Step 2: 对 Top-100 候选人在图中做路径匹配 → Top-20
"""

from typing import List, Dict, Any
from dataclasses import dataclass
from loguru import logger

from app.graph.client import get_neo4j


@dataclass
class GraphMatchScore:
    """图路径匹配各维度得分"""
    candidate_id: str
    direct_skill_score: float = 0.0
    transitive_skill_score: float = 0.0
    education_score: float = 0.0
    experience_score: float = 0.0
    total_score: float = 0.0
    details: Dict[str, Any] = None


def compute_match_scores(
    candidate_ids: List[str],
    job_id: str,
    weights: Dict[str, float] = None,
) -> List[GraphMatchScore]:
    """批量计算候选人与岗位的图谱匹配分数

    Args:
        candidate_ids: 候选人的 candidate_id 列表 (Top-100)
        job_id: 岗位 ID
        weights: 融合权重，默认 {"direct_skill": 0.5, "transitive": 0.2, "experience": 0.2, "education": 0.1}

    Returns:
        按 total_score 降序排列的匹配分数
    """
    if weights is None:
        weights = {
            "direct_skill": 0.5,
            "transitive": 0.2,
            "experience": 0.2,
            "education": 0.1,
        }

    client = get_neo4j()
    scores: List[GraphMatchScore] = []

    for cid in candidate_ids:
        result = _match_single(client, cid, job_id)
        total = (
            result.direct_skill_score * weights["direct_skill"]
            + result.transitive_skill_score * weights["transitive"]
            + result.experience_score * weights["experience"]
            + result.education_score * weights["education"]
        )
        result.total_score = round(total, 4)
        scores.append(result)

    scores.sort(key=lambda x: x.total_score, reverse=True)
    return scores


def _match_single(client, candidate_id: str, job_id: str) -> GraphMatchScore:
    """单个候选人的图匹配计算"""

    # ── 直接技能匹配 ──
    direct_query = """
    MATCH (c:Candidate {id: $candidate_id})-[hc:HAS_SKILL]->(s:Skill)
          <-[rj:REQUIRES_SKILL]-(j:Job {id: $job_id})
    RETURN s.name AS skill,
           coalesce(hc.level, 3) AS candidate_level,
           coalesce(hc.years, 0) AS candidate_years,
           coalesce(rj.weight, 1.0) AS job_weight,
           coalesce(rj.mandatory, false) AS mandatory,
           coalesce(rj.min_years, 0) AS min_years
    """
    direct_results = client.run_query(direct_query, {
        "candidate_id": candidate_id, "job_id": job_id,
    })

    direct_score = 0.0
    for r in direct_results:
        year_ratio = 1.0
        if r["min_years"] > 0 and r["candidate_years"] > 0:
            year_ratio = min(r["candidate_years"] / r["min_years"], 1.0)
        direct_score += r["job_weight"] * (r["candidate_level"] / 5.0) * year_ratio

    # ── 传递技能匹配 ──
    transitive_query = """
    MATCH (c:Candidate {id: $candidate_id})-[hc:HAS_SKILL]->(s1:Skill)
          -[r:RELATED_TO]->(s2:Skill)<-[rj:REQUIRES_SKILL]
          -(j:Job {id: $job_id})
    WHERE NOT (c)-[:HAS_SKILL]->(s2)
    RETURN s2.name AS required_skill,
           s1.name AS candidate_skill,
           coalesce(r.similarity, 0.0) AS skill_similarity,
           coalesce(hc.level, 3) AS candidate_level,
           coalesce(rj.weight, 1.0) AS job_weight
    """
    transitive_results = client.run_query(transitive_query, {
        "candidate_id": candidate_id, "job_id": job_id,
    })

    transitive_score = 0.0
    for r in transitive_results:
        transitive_score += (
            (r["candidate_level"] / 5.0)
            * r["skill_similarity"]
            * r["job_weight"]
            * 0.7  # 传递匹配衰减因子
        )

    # ── 学历匹配 ──
    edu_query = """
    MATCH (c:Candidate {id: $candidate_id})-[:HAS_EDUCATION]->(e:Education)
    MATCH (j:Job {id: $job_id})-[:REQUIRES_EDUCATION]->(req:Education)
    RETURN e.degree AS candidate_degree, req.degree AS required_degree
    """
    edu_results = client.run_query(edu_query, {
        "candidate_id": candidate_id, "job_id": job_id,
    })

    degree_map = {"high_school": 1, "associate": 2, "bachelor": 3, "master": 4, "phd": 5}
    education_score = 0.0
    for r in edu_results:
        cd = degree_map.get(r["candidate_degree"].lower(), 1)
        rd = degree_map.get(r["required_degree"].lower(), 1)
        education_score = min(cd / rd, 1.0) if rd > 0 else 1.0
        break  # 取第一个匹配

    # ── 经验年限匹配 (简化：候选人 total_years vs 岗位要求) ──
    exp_query = """
    MATCH (c:Candidate {id: $candidate_id})-[he:HAS_EXPERIENCE]->(e:Experience)
    RETURN sum(coalesce(he.duration_months, 0)) / 12.0 AS total_years
    """
    exp_results = client.run_query(exp_query, {"candidate_id": candidate_id})
    total_years = exp_results[0]["total_years"] if exp_results else 0
    experience_score = min(total_years / 10.0, 1.0)  # 假设 10 年为满分

    return GraphMatchScore(
        candidate_id=candidate_id,
        direct_skill_score=round(direct_score, 4),
        transitive_skill_score=round(transitive_score, 4),
        education_score=round(education_score, 4),
        experience_score=round(experience_score, 4),
        details={
            "direct_matches": direct_results,
            "transitive_matches": transitive_results,
            "education_matches": edu_results,
            "total_years": total_years,
        },
    )


def get_top_n(scores: List[GraphMatchScore], n: int = 20) -> List[GraphMatchScore]:
    """取 Top-N"""
    return scores[:n]
