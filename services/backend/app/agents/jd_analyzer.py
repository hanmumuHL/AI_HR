"""
JD 解析 Agent
Paddle OCR API → DeepSeek 结构化提取 → Pydantic 校验 + 自动重试
"""

import json
import hashlib
from typing import Optional
from loguru import logger

from app.core.llm_factory import get_llm_factory
from app.core.cache import get_cache_json, set_cache_json
from app.models.job import JDParsed, JobRequirement, JobEducationRequirement
from app.tools.ocr_tools import ocr_extract_text


JD_PARSE_PROMPT = """你是一个专业的职位描述(JD)解析器。从以下JD文本中提取结构化信息，严格按 JSON 格式返回。

## 字段说明
- title: 职位名称
- department: 所属部门
- level_required: 要求的职级（如 junior/mid/senior/staff）
- salary_range: 薪资范围（如 "20k-35k"）
- description: 职位描述原文摘要
- required_skills: 技能要求列表。每个技能含 name(技能名)、category(类别: programming/framework/database/cloud/soft/domain)、weight(重要度0-1, 越高越重要)、mandatory(是否硬性要求 true/false)、min_years(最低年限要求)
- required_education: 学历要求列表。每个含 school(学校, 无要求则为空)、major(专业)、degree(学位: bachelor/master/phd/any)
- nice_to_have: 加分项列表，每条一个字符串
- responsibilities: 岗位职责列表，每条一个字符串
- summary: 用一段话总结该岗位的核心要求

## 输出格式
返回纯 JSON，不要包含 ```json 标记，不要有任何额外文字:
{
  "title": "",
  "department": "",
  "level_required": "",
  "salary_range": "",
  "description": "",
  "required_skills": [{"name": "", "category": "", "weight": 1.0, "mandatory": true, "min_years": 0}],
  "required_education": [{"school": "", "major": "", "degree": ""}],
  "nice_to_have": [],
  "responsibilities": [],
  "summary": ""
}

## JD文本
{text}"""

MAX_RETRIES = 3


async def analyze_jd(file_bytes: bytes, file_name: str) -> JDParsed:
    """解析职位描述文件

    流程:
    1. OCR 提取文本 (PyPDF2/docx 降级)
    2. 检查 Redis 缓存（按文件内容 hash）
    3. DeepSeek 结构化提取
    4. Pydantic 校验 + 最多 3 次重试
    5. 返回结构化 JDParsed
    """
    logger.info(f"🔄 开始解析 JD: {file_name}")

    # Step 0: 检查缓存
    file_hash = hashlib.sha256(file_bytes).hexdigest()[:16]
    cache_key = f"jd:parsed:{file_hash}"
    cached = await get_cache_json(cache_key)
    if cached:
        try:
            return JDParsed(**cached)
        except Exception:
            pass  # 缓存数据异常，重新解析

    # Step 1: OCR 提取文本
    text = ocr_extract_text(file_bytes, file_name)
    if not text.strip():
        raise ValueError(f"OCR 提取文本为空: {file_name}")

    logger.debug(f"JD OCR 提取文本: {len(text)} chars, preview: {text[:100]}...")

    # Step 2: DeepSeek 结构化提取 (含重试)
    parsed = await _extract_with_retry(text)
    if parsed is None:
        raise RuntimeError(f"JD解析失败: 经 {MAX_RETRIES} 次重试后仍无法提取有效结构化数据")

    # Step 3: 写入缓存
    await set_cache_json(cache_key, parsed.model_dump(), ttl=86400)

    logger.info(f"✅ JD解析完成: {file_name} → {parsed.title}, {len(parsed.required_skills)} 技能要求")
    return parsed


async def _extract_with_retry(text: str) -> Optional[JDParsed]:
    """LLM 结构化提取，带重试机制"""
    llm = get_llm_factory()
    prompt = JD_PARSE_PROMPT.replace("{text}", text[:8000])

    from langchain_core.messages import HumanMessage, SystemMessage

    last_error = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            logger.debug(f"JD LLM 提取 第 {attempt}/{MAX_RETRIES} 次")

            messages = [
                SystemMessage(content="你是一个精确的职位描述解析器。只返回 JSON，不要任何额外文字。"),
                HumanMessage(content=prompt),
            ]

            result = await llm.invoke(messages, preferred_provider="deepseek")

            content = result.content if hasattr(result, 'content') else str(result)
            logger.debug(f"JD LLM 原始响应 (前300字符): {content[:300]}")

            parsed = _parse_llm_json(content)

            if parsed:
                return parsed
            else:
                last_error = f"JSON 解析失败: 响应长度={len(content)}"
                logger.warning(f"⚠️ JD 第 {attempt} 次: {last_error}, 内容预览: {content[:200]}")

        except Exception as e:
            last_error = f"LLM调用异常: {type(e).__name__}: {e}"
            logger.warning(f"⚠️ JD 第 {attempt} 次: {last_error}")

        # 重试时强化 Prompt
        if attempt < MAX_RETRIES:
            prompt = JD_PARSE_PROMPT.replace("{text}", text[:8000])
            prompt += f"\n\n## 注意：上次返回格式有误 ({last_error})，请确保只返回有效的 JSON。"

    logger.error(f"❌ JD解析最终失败: {last_error}")
    return None


def _parse_llm_json(content: str) -> Optional[JDParsed]:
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
        logger.debug(f"JD: 未找到有效 JSON 对象: 内容长度={len(content)}")
        return None

    text = text[start:end + 1]

    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        logger.debug(f"JD JSON 解析失败: {e}, 文本前200字符: {text[:200]}")
        return None

    try:
        skills = []
        for s in data.get("required_skills", []):
            try:
                skills.append(JobRequirement(
                    name=str(s.get("name", "")),
                    category=str(s.get("category", "unknown")),
                    weight=float(s.get("weight", 1.0)),
                    mandatory=bool(s.get("mandatory", False)),
                    min_years=float(s.get("min_years", 0)),
                ))
            except Exception:
                pass

        educations = []
        for e in data.get("required_education", []):
            try:
                educations.append(JobEducationRequirement(
                    school=str(e.get("school", "")),
                    major=str(e.get("major", "")),
                    degree=str(e.get("degree", "")),
                ))
            except Exception:
                pass

        nice_to_have = [str(x) for x in data.get("nice_to_have", [])]
        responsibilities = [str(x) for x in data.get("responsibilities", [])]

        return JDParsed(
            title=str(data.get("title", "")),
            department=str(data.get("department", "")),
            level_required=str(data.get("level_required", "")),
            salary_range=str(data.get("salary_range", "")),
            description=str(data.get("description", "")),
            required_skills=skills,
            required_education=educations,
            nice_to_have=nice_to_have,
            responsibilities=responsibilities,
            summary=str(data.get("summary", "")),
        )
    except Exception as e:
        logger.debug(f"JD Pydantic 构造失败: {e}")
        return None
