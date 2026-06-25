"""
简历解析 Agent
Paddle OCR API → DeepSeek 结构化提取 → Pydantic 校验 + 自动重试
"""

import json
import hashlib
from typing import Optional
from loguru import logger

from app.core.llm_factory import get_llm_factory, make_cache_key
from app.core.cache import get_cache_json, set_cache_json
from app.models.candidate import CandidateParsed, CandidateBasic, Skill, Education, Experience, Project
from app.tools.ocr_tools import ocr_extract_text


RESUME_PARSE_PROMPT = """你是一个专业的简历解析器。从以下简历文本中提取结构化信息，严格按 JSON 格式返回。

## 字段说明
- basic.name: 候选人姓名
- basic.email: 邮箱
- basic.phone: 手机号
- basic.total_years: 总工作年限（数字）
- basic.current_level: 当前职级（如 junior/mid/senior/staff）
- basic.languages: 掌握的语言列表，如 ["中文", "English"]
- skills: 技能列表。每个技能含 name(技能名)、category(类别: programming/framework/database/cloud/soft/domain)、level(熟练度1-5)、years(使用年限)
- educations: 教育列表。每个含 school、major、degree(bachelor/master/phd)、start_year、end_year
- experiences: 工作经历列表。每个含 company_name、title、start_date、end_date、description、duration_months(月数)、role
- projects: 项目列表。每个含 name、description、tech_stack(技术栈列表)、role(担任角色)
- summary: 用一段话总结候选人核心优势

## 输出格式
返回纯 JSON，不要包含 ```json 标记，不要有任何额外文字:
{
  "basic": {"name": "", "email": "", "phone": "", "total_years": 0, "current_level": "", "languages": []},
  "skills": [{"name": "", "category": "", "level": 3, "years": 0}],
  "educations": [{"school": "", "major": "", "degree": "", "start_year": 0, "end_year": 0}],
  "experiences": [{"company_name": "", "title": "", "start_date": "", "end_date": "", "description": "", "duration_months": 0, "role": ""}],
  "projects": [{"name": "", "description": "", "tech_stack": [], "role": ""}],
  "summary": ""
}

## 简历文本
{text}"""

MAX_RETRIES = 3


async def parse_resume(file_bytes: bytes, file_name: str) -> CandidateParsed:
    """解析简历文件

    流程:
    1. OCR 提取文本 (PyPDF2/docx 降级)
    2. 检查 Redis 缓存（按文件内容 hash）
    3. DeepSeek 结构化提取
    4. Pydantic 校验 + 最多 3 次重试
    5. 返回结构化 CandidateParsed
    """
    logger.info(f"🔄 开始解析简历: {file_name}")

    # Step 0: 检查缓存
    file_hash = hashlib.sha256(file_bytes).hexdigest()[:16]
    cache_key = f"resume:parsed:{file_hash}"
    cached = await get_cache_json(cache_key)
    if cached:
        try:
            return CandidateParsed(**cached)
        except Exception:
            pass  # 缓存数据异常，重新解析

    # Step 1: OCR 提取文本
    text = ocr_extract_text(file_bytes, file_name)
    if not text.strip():
        raise ValueError(f"OCR 提取文本为空: {file_name}")

    logger.debug(f"OCR 提取文本: {len(text)} chars, preview: {text[:100]}...")

    # Step 2: DeepSeek 结构化提取 (含重试)
    parsed = await _extract_with_retry(text)
    if parsed is None:
        raise RuntimeError(f"简历解析失败: 经 {MAX_RETRIES} 次重试后仍无法提取有效结构化数据")

    # Step 3: 写入缓存
    await set_cache_json(cache_key, parsed.model_dump(), ttl=86400)

    logger.info(f"✅ 简历解析完成: {file_name} → {parsed.basic.name}, {len(parsed.skills)} skills")
    return parsed


async def _extract_with_retry(text: str) -> Optional[CandidateParsed]:
    """LLM 结构化提取，带重试机制"""
    llm = get_llm_factory()
    prompt = RESUME_PARSE_PROMPT.replace("{text}", text[:8000])

    from langchain_core.messages import HumanMessage, SystemMessage

    last_error = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            logger.debug(f"LLM 提取 第 {attempt}/{MAX_RETRIES} 次")

            messages = [
                SystemMessage(content="你是一个精确的简历解析器。只返回 JSON，不要任何额外文字。"),
                HumanMessage(content=prompt),
            ]

            result = await llm.invoke(messages, preferred_provider="deepseek")

            # 提取 JSON
            content = result.content if hasattr(result, 'content') else str(result)
            logger.debug(f"LLM 原始响应 (前300字符): {content[:300]}")

            parsed = _parse_llm_json(content)

            if parsed:
                return parsed
            else:
                last_error = f"JSON 解析失败: 响应长度={len(content)}"
                logger.warning(f"⚠️ 第 {attempt} 次: {last_error}, 内容预览: {content[:200]}")

        except Exception as e:
            last_error = f"LLM调用异常: {type(e).__name__}: {e}"
            logger.warning(f"⚠️ 第 {attempt} 次: {last_error}")

        # 重试时强化 Prompt
        if attempt < MAX_RETRIES:
            prompt = RESUME_PARSE_PROMPT.replace("{text}", text[:8000])
            prompt += f"\n\n## 注意：上次返回格式有误 ({last_error})，请确保只返回有效的 JSON。"

    logger.error(f"❌ 简历解析最终失败: {last_error}")
    return None


def _parse_llm_json(content: str) -> Optional[CandidateParsed]:
    """从 LLM 输出中提取并校验 JSON"""
    text = content.strip()

    # 移除 markdown 代码块
    for marker in ["```json", "```"]:
        if text.startswith(marker):
            text = text[len(marker):].strip()
            if text.endswith("```"):
                text = text[:-3].strip()
            break

    # 找到 JSON 起止位置
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        logger.debug(f"未找到有效 JSON 对象: 内容长度={len(content)}")
        return None

    text = text[start:end + 1]

    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        logger.debug(f"JSON 解析失败: {e}, 文本前200字符: {text[:200]}")
        return None

    try:
        basic = CandidateBasic(
            name=str(data.get("basic", {}).get("name", "")),
            email=str(data.get("basic", {}).get("email", "")),
            phone=str(data.get("basic", {}).get("phone", "")),
            total_years=float(data.get("basic", {}).get("total_years", 0) or 0),
            current_level=str(data.get("basic", {}).get("current_level", "")),
            languages=list(data.get("basic", {}).get("languages", [])),
        )

        skills = []
        for s in data.get("skills", []):
            try:
                skills.append(Skill(**s))
            except Exception:
                pass  # 跳过无法解析的技能

        educations = []
        for e in data.get("educations", []):
            try:
                educations.append(Education(**e))
            except Exception:
                pass

        experiences = []
        for exp in data.get("experiences", []):
            try:
                experiences.append(Experience(**exp))
            except Exception:
                pass

        projects = []
        for p in data.get("projects", []):
            try:
                projects.append(Project(**p))
            except Exception:
                pass

        return CandidateParsed(
            basic=basic,
            skills=skills,
            educations=educations,
            experiences=experiences,
            projects=projects,
            summary=str(data.get("summary", "")),
        )
    except Exception as e:
        logger.debug(f"Pydantic 构造失败: {e}")
        return None
