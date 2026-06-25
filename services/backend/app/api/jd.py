"""
JD API: 上传 + 解析 + 三库写入
"""

import uuid
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from loguru import logger

from app.core.security import get_current_user, require_hr, UserInfo
from app.core.database import execute, fetch_one, fetch_all
from app.models.job import JDParsed, JobResponse, JobRequirement, JobEducationRequirement
from app.agents.jd_analyzer import analyze_jd
from app.graph.client import get_neo4j
from app.graph.job_ops import add_required_skills, add_required_education
from app.rag.embedding import get_embedding
from app.rag.milvus_client import get_milvus, ChunkRecord, ParentRecord
from app.rag.chunker import chunk_text

router = APIRouter()


@router.post("/analyze")
async def analyze_jd_endpoint(
    file: UploadFile = File(...),
    user: UserInfo = Depends(require_hr),
):
    """上传并解析职位描述 — 完整数据链路"""
    logger.info(f"📋 JD 上传: {file.filename} by {user.user_id}")

    # ── 0. 读取文件 ──
    try:
        file_bytes = await file.read()
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"文件读取失败: {e}")

    if len(file_bytes) == 0:
        raise HTTPException(status_code=400, detail="文件为空")

    file_name = file.filename or "unknown"

    # ── 1. OCR + LLM 解析 ──
    try:
        parsed: JDParsed = await analyze_jd(file_bytes, file_name)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        logger.error(f"JD解析异常: {e}")
        raise HTTPException(status_code=500, detail=f"解析失败: {e}")

    # ── 2. MySQL 写入 (主源) ──
    job_id = uuid.uuid4().hex[:16]

    try:
        import json as _json
        await execute(
            """INSERT INTO jobs (id, title, department, level_required, salary_range, description, requirements, status)
               VALUES (:id, :title, :department, :level, :salary, :desc, :reqs, 'open')""",
            {
                "id": job_id,
                "title": parsed.title or "未命名岗位",
                "department": parsed.department or "",
                "level": parsed.level_required or "",
                "salary": parsed.salary_range or "",
                "desc": parsed.description or "",
                "reqs": parsed.model_dump_json(),
            },
        )
        logger.info(f"✅ MySQL 写入: job={job_id}, title={parsed.title}")
    except Exception as e:
        logger.error(f"MySQL 写入失败: {e}")
        raise HTTPException(status_code=500, detail=f"数据存储失败: {e}")

    # ── 3. Neo4j 知识图谱写入 ──
    try:
        neo4j = get_neo4j()
        neo4j.upsert_job(job_id, embedding_id=job_id)

        # 写入技能要求
        if parsed.required_skills:
            add_required_skills(job_id, [s.model_dump() for s in parsed.required_skills])

        # 写入学历要求
        if parsed.required_education:
            add_required_education(job_id, [e.model_dump() for e in parsed.required_education])

        logger.info(f"✅ Neo4j 写入: job={job_id}")
    except Exception as e:
        logger.error(f"Neo4j 写入失败 (非致命): {e}")

    # ── 4. Milvus 向量写入 ──
    try:
        embedding = get_embedding()
        milvus = get_milvus()

        embed_text = _build_jd_embed_text(parsed)

        children, parent = chunk_text(
            embed_text,
            source_type="jd",
            source_id=job_id,
        )

        if children:
            child_embs = embedding.encode(
                [c.text for c in children],
                return_dense_512=True,
                return_dense_2048=False,
                return_sparse=True,
                batch_size=4,
            )
            chunk_records = []
            for chunk, emb in zip(children, child_embs):
                chunk_records.append(ChunkRecord(
                    id=chunk.id,
                    parent_id=chunk.parent_id,
                    text=chunk.text,
                    dense_512=emb.dense_512,
                    sparse=emb.sparse,
                    source_type="jd",
                    source_id=job_id,
                ))
            milvus.insert_chunks(chunk_records)

        parent_emb = embedding.encode_single(parent.text, return_dense_2048=True)
        milvus.insert_parents([ParentRecord(
            id=parent.id,
            text=parent.text,
            dense_2048=parent_emb.dense_2048,
            source_type="jd",
            source_id=job_id,
        )])

        logger.info(f"✅ Milvus 写入: job={job_id}, chunks={len(children)}")
    except Exception as e:
        logger.error(f"Milvus 写入失败 (非致命): {e}")

    # ── 5. 返回 ──
    return {
        "job_id": job_id,
        "file_name": file_name,
        "status": "parsed",
        "parsed_data": parsed.model_dump(),
        "message": f"解析完成: {parsed.title}, {len(parsed.required_skills)} 项技能要求, "
                   f"{len(parsed.required_education)} 条学历要求",
    }


@router.get("/{job_id}", response_model=JobResponse)
async def get_job(
    job_id: str,
    user: UserInfo = Depends(get_current_user),
):
    """获取岗位详情（从 MySQL）"""
    row = await fetch_one(
        "SELECT * FROM jobs WHERE id = :id",
        {"id": job_id},
    )
    if not row:
        raise HTTPException(status_code=404, detail="岗位不存在")

    import json
    parsed_data = None
    if row.get("requirements"):
        try:
            parsed_data = json.loads(row["requirements"]) if isinstance(row["requirements"], str) else row["requirements"]
        except (json.JSONDecodeError, TypeError):
            pass

    return JobResponse(
        id=row["id"],
        title=row["title"],
        department=row.get("department", ""),
        level_required=row.get("level_required", ""),
        salary_range=row.get("salary_range", ""),
        status=row.get("status", "open"),
        parsed_data=JDParsed(**parsed_data) if parsed_data else None,
        created_at=row.get("created_at"),
    )


@router.get("/")
async def list_jobs(
    status: str = None,
    user: UserInfo = Depends(get_current_user),
):
    """获取岗位列表"""
    if status:
        rows = await fetch_all(
            "SELECT id, title, department, level_required, salary_range, status, created_at FROM jobs WHERE status = :status ORDER BY created_at DESC",
            {"status": status},
        )
    else:
        rows = await fetch_all(
            "SELECT id, title, department, level_required, salary_range, status, created_at FROM jobs ORDER BY created_at DESC",
        )

    return {
        "jobs": [
            {
                "id": r["id"],
                "title": r["title"],
                "department": r.get("department", ""),
                "level_required": r.get("level_required", ""),
                "salary_range": r.get("salary_range", ""),
                "status": r.get("status", "open"),
                "created_at": str(r.get("created_at", "")),
            }
            for r in rows
        ],
        "total": len(rows),
    }


def _build_jd_embed_text(parsed: JDParsed) -> str:
    """构造用于 embedding 的 JD 文本"""
    parts = []

    parts.append(f"职位: {parsed.title}")
    if parsed.department:
        parts.append(f"部门: {parsed.department}")
    if parsed.level_required:
        parts.append(f"职级: {parsed.level_required}")
    if parsed.salary_range:
        parts.append(f"薪资: {parsed.salary_range}")

    if parsed.required_skills:
        skill_strs = [f"{s.name}({s.category}, 权重{s.weight}, {'必须' if s.mandatory else '优先'}, {s.min_years}年+)" for s in parsed.required_skills]
        parts.append(f"技能要求: {'; '.join(skill_strs)}")

    if parsed.required_education:
        edu_strs = [f"{e.degree} {e.major}@{e.school}" for e in parsed.required_education]
        parts.append(f"学历要求: {'; '.join(edu_strs)}")

    if parsed.responsibilities:
        parts.append(f"职责: {'; '.join(parsed.responsibilities)}")

    if parsed.nice_to_have:
        parts.append(f"加分项: {'; '.join(parsed.nice_to_have)}")

    if parsed.summary:
        parts.append(f"摘要: {parsed.summary}")

    return "\n".join(parts)
