"""
简历 API: 上传 + 解析 + 三库写入
"""

import uuid
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from loguru import logger

from app.core.security import get_current_user, require_hr, UserInfo
from app.core.database import execute, fetch_one, fetch_all, insert_and_get_id
from app.models.candidate import ResumeUploadResponse, CandidateParsed
from app.agents.resume_parser import parse_resume
from app.graph.client import get_neo4j
from app.graph.candidate_ops import add_skills, add_education, add_experiences, add_projects
from app.rag.embedding import get_embedding
from app.rag.milvus_client import get_milvus, ChunkRecord, ParentRecord
from app.rag.chunker import chunk_text

router = APIRouter()


@router.post("/upload", response_model=ResumeUploadResponse)
async def upload_resume(
    file: UploadFile = File(...),
    user: UserInfo = Depends(require_hr),
):
    """上传并解析简历 — 完整数据链路"""
    logger.info(f"📄 简历上传: {file.filename} by {user.user_id}")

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
        parsed: CandidateParsed = await parse_resume(file_bytes, file_name)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        logger.error(f"简历解析异常: {e}")
        raise HTTPException(status_code=500, detail=f"解析失败: {e}")

    # ── 2. MySQL 写入 (主源) ──
    candidate_id = uuid.uuid4().hex[:16]
    resume_id = uuid.uuid4().hex[:16]

    try:
        import json as _json
        await execute(
            """INSERT INTO candidates (id, name, email, phone, total_years, current_level, languages, status)
               VALUES (:id, :name, :email, :phone, :years, :level, :langs, 'new')""",
            {
                "id": candidate_id,
                "name": parsed.basic.name or "未知",
                "email": parsed.basic.email or "",
                "phone": parsed.basic.phone or "",
                "years": parsed.basic.total_years or 0,
                "level": parsed.basic.current_level or "",
                "langs": _json.dumps(parsed.basic.languages, ensure_ascii=False) if parsed.basic.languages else "[]",
            },
        )
        await execute(
            """INSERT INTO resumes (id, candidate_id, file_name, status, parsed_json)
               VALUES (:id, :candidate_id, :file_name, 'parsed', :parsed_json)""",
            {
                "id": resume_id,
                "candidate_id": candidate_id,
                "file_name": file_name,
                "parsed_json": parsed.model_dump_json(),
            },
        )
        logger.info(f"✅ MySQL 写入: candidate={candidate_id}, resume={resume_id}")
    except Exception as e:
        logger.error(f"MySQL 写入失败: {e}")
        raise HTTPException(status_code=500, detail=f"数据存储失败: {e}")

    # ── 3. Neo4j 知识图谱写入 ──
    try:
        neo4j = get_neo4j()
        neo4j.upsert_candidate(candidate_id, embedding_id=candidate_id)

        # 写入技能、教育、经历、项目
        if parsed.skills:
            add_skills(candidate_id, [s.model_dump() for s in parsed.skills])
        if parsed.educations:
            add_education(candidate_id, [e.model_dump() for e in parsed.educations])
        if parsed.experiences:
            add_experiences(candidate_id, [e.model_dump() for e in parsed.experiences])
        if parsed.projects:
            add_projects(candidate_id, [p.model_dump() for p in parsed.projects])

        logger.info(f"✅ Neo4j 写入: candidate={candidate_id}")
    except Exception as e:
        logger.error(f"Neo4j 写入失败 (非致命): {e}")
        # Neo4j 失败不阻塞主流程

    # ── 4. Milvus 向量写入 ──
    try:
        embedding = get_embedding()
        milvus = get_milvus()

        # 构建用于 embedding 的文本（基本信息 + 技能 + 经历摘要）
        embed_text = _build_embed_text(parsed)

        # Chunk 切分
        children, parent = chunk_text(
            embed_text,
            source_type="resume",
            source_id=candidate_id,
        )

        if children:
            # 编码子块 (512d + sparse)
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
                    source_type="resume",
                    source_id=candidate_id,
                ))
            milvus.insert_chunks(chunk_records)

        # 编码父块 (1024d)
        parent_emb = embedding.encode_single(parent.text, return_dense_2048=True)
        milvus.insert_parents([ParentRecord(
            id=parent.id,
            text=parent.text,
            dense_2048=parent_emb.dense_2048,
            source_type="resume",
            source_id=candidate_id,
        )])

        logger.info(f"✅ Milvus 写入: candidate={candidate_id}, chunks={len(children)}")
    except Exception as e:
        logger.error(f"Milvus 写入失败 (非致命): {e}")

    # ── 5. MinIO 存储原始文件 (非阻塞) ──
    try:
        import asyncio
        from app.tools.file_tools import upload_to_minio
        asyncio.create_task(upload_to_minio(file_bytes, file_name))
    except Exception:
        pass  # MinIO 失败不影响

    return ResumeUploadResponse(
        candidate_id=candidate_id,
        resume_id=resume_id,
        file_name=file_name,
        status="parsed",
        parsed_data=parsed,
        message=f"解析完成: {parsed.basic.name}, {len(parsed.skills)} 项技能, "
                f"{len(parsed.experiences)} 段经历, {len(parsed.educations)} 条教育",
    )


@router.get("/{candidate_id}")
async def get_candidate(
    candidate_id: str,
    user: UserInfo = Depends(get_current_user),
):
    """获取候选人详情（从 MySQL）"""
    row = await fetch_one(
        "SELECT * FROM candidates WHERE id = :id",
        {"id": candidate_id},
    )
    if not row:
        raise HTTPException(status_code=404, detail="候选人不存在")

    # 获取解析数据
    resume_row = await fetch_one(
        "SELECT parsed_json FROM resumes WHERE candidate_id = :id ORDER BY created_at DESC LIMIT 1",
        {"id": candidate_id},
    )

    import json
    parsed_data = None
    if resume_row and resume_row.get("parsed_json"):
        try:
            parsed_data = json.loads(resume_row["parsed_json"])
        except json.JSONDecodeError:
            pass

    return {
        "id": row["id"],
        "name": row["name"],
        "email": row["email"],
        "phone": row["phone"],
        "status": row["status"],
        "total_years": float(row["total_years"]) if row.get("total_years") else None,
        "current_level": row.get("current_level", ""),
        "languages": row.get("languages", []),
        "parsed_data": parsed_data,
        "created_at": str(row.get("created_at", "")),
    }


@router.get("/")
async def list_candidates(
    status: str = None,
    user: UserInfo = Depends(get_current_user),
):
    """获取候选人列表"""
    if status:
        rows = await fetch_all(
            "SELECT id, name, email, phone, total_years, current_level, status, created_at FROM candidates WHERE status = :status ORDER BY created_at DESC",
            {"status": status},
        )
    else:
        rows = await fetch_all(
            "SELECT id, name, email, phone, total_years, current_level, status, created_at FROM candidates ORDER BY created_at DESC",
        )

    return {
        "candidates": [
            {
                "id": r["id"],
                "name": r.get("name", ""),
                "email": r.get("email", ""),
                "phone": r.get("phone", ""),
                "total_years": float(r["total_years"]) if r.get("total_years") else None,
                "current_level": r.get("current_level", ""),
                "status": r.get("status", "new"),
                "created_at": str(r.get("created_at", "")),
            }
            for r in rows
        ],
        "total": len(rows),
    }


def _build_embed_text(parsed: CandidateParsed) -> str:
    """构造用于 embedding 的文本"""
    parts = []

    b = parsed.basic
    parts.append(f"姓名: {b.name}")
    parts.append(f"工作年限: {b.total_years}年, 职级: {b.current_level}")
    parts.append(f"语言: {', '.join(b.languages)}")

    if parsed.skills:
        skill_strs = [f"{s.name}({s.category}, 熟练度{s.level}, {s.years}年)" for s in parsed.skills]
        parts.append(f"技能: {'; '.join(skill_strs)}")

    if parsed.experiences:
        exp_strs = [f"{e.title}@{e.company_name}, {e.duration_months}个月" for e in parsed.experiences]
        parts.append(f"工作经历: {'; '.join(exp_strs)}")

    if parsed.educations:
        edu_strs = [f"{e.degree} {e.major}@{e.school}" for e in parsed.educations]
        parts.append(f"教育: {'; '.join(edu_strs)}")

    if parsed.summary:
        parts.append(f"总结: {parsed.summary}")

    return "\n".join(parts)
