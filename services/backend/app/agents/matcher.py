"""
人岗匹配 Agent
三步 Pipeline: 向量粗筛 → 图谱精排 → LLM 精排 + 可解释推理
"""

import json
from typing import List, Optional
from loguru import logger

from app.core.llm_factory import get_llm_factory
from app.core.database import fetch_one, fetch_all
from app.rag.retriever import get_retriever
from app.graph.matching_ops import compute_match_scores, get_top_n, GraphMatchScore
from app.models.match import MatchResultItem


MATCH_RANKING_PROMPT = """你是一位资深招聘专家。请根据以下信息，对候选人进行最终排名并给出可解释的推荐理由。

## 岗位要求
- 职位: {job_title}
- 部门: {job_department}
- 职级要求: {job_level}
- 技能要求: {job_skills}
- 学历要求: {job_education}
- 职责: {job_responsibilities}
- 摘要: {job_summary}

## 候选人列表（已按图谱匹配分数预排序）
{candidates_text}

## 任务
对上述候选人进行综合评估，按匹配度从高到低排序，输出 Top-10 排名。
每个候选人给出:
1. match_score: 综合匹配分 (0-100)
2. reasoning: 2-3句话推荐理由，说明优势与风险
3. skill_gap: 技能缺口（候选人缺少哪些关键技能）
4. recommendation: "strong_recommend" | "recommend" | "consider" | "not_recommend"

## 输出格式
返回纯 JSON，不要包含 ```json 标记:
{{
  "rankings": [
    {{
      "candidate_id": "...",
      "match_score": 85,
      "reasoning": "该候选人...",
      "skill_gap": ["缺失技能1", "缺失技能2"],
      "recommendation": "strong_recommend"
    }}
  ]
}}"""


async def match_candidates(
    job_id: str,
    job_description: str = None,
    candidate_ids: List[str] = None,
    top_k: int = 100,
) -> List[MatchResultItem]:
    """执行人岗匹配 — 三步 Pipeline

    Args:
        job_id: 岗位 ID
        job_description: 岗位描述文本（用于向量检索，None 则从 DB 获取）
        candidate_ids: 候选 candidate_id 列表（None 则自动检索）
        top_k: 粗筛数量

    Returns:
        按 total_score 降序排列的匹配结果
    """
    logger.info(f"🎯 开始匹配: job={job_id}, top_k={top_k}")

    retriever = get_retriever()

    # ── Step 1: Milvus 混合检索粗筛 → Top-K ──
    if not candidate_ids:
        # 获取 JD 描述用于向量检索
        if not job_description:
            jd_row = await fetch_one(
                "SELECT requirements FROM jobs WHERE id = :id",
                {"id": job_id},
            )
            if jd_row and jd_row.get("requirements"):
                try:
                    reqs = json.loads(jd_row["requirements"]) if isinstance(jd_row["requirements"], str) else jd_row["requirements"]
                    jd_parts = [reqs.get("title", "")]
                    if reqs.get("required_skills"):
                        jd_parts.append(" ".join(s.get("name", "") for s in reqs["required_skills"]))
                    if reqs.get("summary"):
                        jd_parts.append(reqs["summary"])
                    job_description = " ".join(filter(None, jd_parts))
                except (json.JSONDecodeError, TypeError):
                    job_description = ""

        if not job_description:
            logger.warning("无 JD 描述文本，跳过向量粗筛")
            # 回退：从 MySQL 获取所有候选人
            rows = await fetch_all("SELECT id FROM candidates WHERE status != 'rejected'")
            candidate_ids = [r["id"] for r in rows]
            logger.info(f"Step 1 回退(全库): {len(candidate_ids)} 候选人")
        else:
            search_results = retriever.search_similar_candidates(
                job_description=job_description,
                top_k=top_k,
            )
            candidate_ids = list(set(r["source_id"] for r in search_results))
            logger.info(f"Step 1 向量粗筛: {len(candidate_ids)} 候选人")

    if not candidate_ids:
        logger.warning("无候选人与该岗位匹配")
        return []

    # ── Step 2: Neo4j 图路径精排 → Top-20 ──
    scores = compute_match_scores(candidate_ids, job_id)
    top20 = get_top_n(scores, n=20)
    logger.info(f"Step 2 图谱精排: Top-{len(top20)}")

    if not top20:
        logger.warning("图谱精排无结果")
        return []

    # ── Step 3: LLM 精排 + 可解释推理 ──
    try:
        llm_ranked = await _llm_rank_candidates(job_id, top20)
        logger.info(f"Step 3 LLM 精排: {len(llm_ranked)} 条结果")
    except Exception as e:
        logger.error(f"LLM 精排失败 (非致命): {e}")
        # 回退：仅使用图谱分数
        llm_ranked = {}
        for s in top20:
            llm_ranked[s.candidate_id] = {
                "match_score": min(s.total_score * 100, 100),
                "reasoning": f"图谱匹配分: {s.total_score:.2f} (LLM精排未执行)",
                "skill_gap": [],
                "recommendation": "consider",
            }

    # ── 组装结果 ──
    results = []
    for s in top20:
        llm_info = llm_ranked.get(s.candidate_id, {})
        # 获取候选人姓名
        name = ""
        try:
            row = await fetch_one(
                "SELECT name FROM candidates WHERE id = :id",
                {"id": s.candidate_id},
            )
            if row:
                name = row.get("name", "")
        except Exception:
            pass

        results.append(MatchResultItem(
            candidate_id=s.candidate_id,
            candidate_name=name,
            total_score=llm_info.get("match_score", min(s.total_score * 100, 100)),
            vector_score=None,  # 不单独存储
            graph_score=round(s.total_score, 4),
            llm_score=llm_info.get("match_score"),
            reasoning=llm_info.get("reasoning", ""),
            graph_path=s.details if s.details else None,
        ))

    results.sort(key=lambda x: x.total_score, reverse=True)
    return results


async def _llm_rank_candidates(
    job_id: str,
    graph_scores: List[GraphMatchScore],
) -> dict:
    """Step 3: LLM 精排 + 可解释推理

    Returns:
        {candidate_id: {match_score, reasoning, skill_gap, recommendation}}
    """
    # 获取岗位详情
    jd_row = await fetch_one(
        "SELECT title, department, level_required, requirements FROM jobs WHERE id = :id",
        {"id": job_id},
    )
    if not jd_row:
        return {}

    job_title = jd_row.get("title", "")
    job_department = jd_row.get("department", "")
    job_level = jd_row.get("level_required", "")

    reqs = {}
    if jd_row.get("requirements"):
        try:
            reqs = json.loads(jd_row["requirements"]) if isinstance(jd_row["requirements"], str) else jd_row["requirements"]
        except (json.JSONDecodeError, TypeError):
            pass

    job_skills = ", ".join(
        f"{s.get('name', '')}({'必须' if s.get('mandatory') else '优先'}, {s.get('min_years', 0)}年+)"
        for s in reqs.get("required_skills", [])
    )
    job_education = ", ".join(
        f"{e.get('degree', '')} {e.get('major', '')}" for e in reqs.get("required_education", [])
    )
    job_responsibilities = "; ".join(reqs.get("responsibilities", []))
    job_summary = reqs.get("summary", "")

    # 获取候选人摘要信息
    candidate_texts = []
    for i, gs in enumerate(graph_scores[:20]):
        row = await fetch_one(
            """SELECT c.name, r.parsed_json
               FROM candidates c
               LEFT JOIN resumes r ON r.candidate_id = c.id
               WHERE c.id = :id
               ORDER BY r.created_at DESC LIMIT 1""",
            {"id": gs.candidate_id},
        )
        if row and row.get("parsed_json"):
            try:
                pd = json.loads(row["parsed_json"]) if isinstance(row["parsed_json"], str) else row["parsed_json"]
                basic = pd.get("basic", {})
                skills = ", ".join(
                    f"{s.get('name', '')}({s.get('category', '')}, L{s.get('level', 3)}, {s.get('years', 0)}年)"
                    for s in pd.get("skills", [])
                )
                exp = "; ".join(
                    f"{e.get('title', '')}@{e.get('company_name', '')}({e.get('duration_months', 0)}月)"
                    for e in pd.get("experiences", [])
                )
                edu = "; ".join(
                    f"{e.get('degree', '')} {e.get('major', '')}@{e.get('school', '')}"
                    for e in pd.get("educations", [])
                )
                candidate_texts.append(
                    f"{i+1}. [{gs.candidate_id}] {basic.get('name', '未知')}\n"
                    f"   图谱分: {gs.total_score:.4f} | 直接技能: {gs.direct_skill_score:.4f} | "
                    f"传递技能: {gs.transitive_skill_score:.4f} | 学历: {gs.education_score:.4f}\n"
                    f"   技能: {skills}\n"
                    f"   经历: {exp}\n"
                    f"   教育: {edu}"
                )
            except Exception:
                candidate_texts.append(
                    f"{i+1}. [{gs.candidate_id}] 图谱分: {gs.total_score:.4f} (数据解析失败)"
                )
        else:
            candidate_texts.append(
                f"{i+1}. [{gs.candidate_id}] 图谱分: {gs.total_score:.4f} (无简历数据)"
            )

    candidates_text = "\n\n".join(candidate_texts)

    # 调用 LLM
    llm = get_llm_factory()
    prompt = MATCH_RANKING_PROMPT.format(
        job_title=job_title,
        job_department=job_department,
        job_level=job_level,
        job_skills=job_skills or "无特殊要求",
        job_education=job_education or "无特殊要求",
        job_responsibilities=job_responsibilities or "无",
        job_summary=job_summary or "无",
        candidates_text=candidates_text,
    )

    from langchain_core.messages import HumanMessage, SystemMessage

    messages = [
        SystemMessage(content="你是一位资深招聘专家。只返回 JSON，不要任何额外文字。"),
        HumanMessage(content=prompt),
    ]

    result = await llm.invoke(messages, preferred_provider="deepseek")
    content = result.content if hasattr(result, 'content') else str(result)

    # 解析 LLM 输出
    text = content.strip()
    for marker in ["```json", "```"]:
        if text.startswith(marker):
            text = text[len(marker):].strip()
            if text.endswith("```"):
                text = text[:-3].strip()
            break

    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1:
        logger.warning(f"LLM 精排: 未找到 JSON, content={content[:200]}")
        return {}

    try:
        data = json.loads(text[start:end + 1])
    except json.JSONDecodeError as e:
        logger.warning(f"LLM 精排 JSON 解析失败: {e}")
        return {}

    # 转为 {candidate_id: info} 字典
    rankings = {}
    for r in data.get("rankings", []):
        cid = r.get("candidate_id", "")
        if cid:
            rankings[cid] = {
                "match_score": float(r.get("match_score", 50)),
                "reasoning": str(r.get("reasoning", "")),
                "skill_gap": list(r.get("skill_gap", [])),
                "recommendation": str(r.get("recommendation", "consider")),
            }

    return rankings
