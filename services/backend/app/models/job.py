"""
岗位 Pydantic 数据模型
"""

from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, Field


class JobRequirement(BaseModel):
    name: str
    category: Optional[str] = "unknown"
    weight: float = 1.0
    mandatory: bool = False
    min_years: Optional[float] = 0.0


class JobEducationRequirement(BaseModel):
    school: Optional[str] = ""
    major: Optional[str] = ""
    degree: str


class JDParsed(BaseModel):
    """LLM 结构化提取后的岗位完整模型"""
    title: str
    department: Optional[str] = ""
    level_required: Optional[str] = ""
    salary_range: Optional[str] = ""
    description: Optional[str] = ""
    required_skills: List[JobRequirement] = Field(default_factory=list)
    required_education: List[JobEducationRequirement] = Field(default_factory=list)
    nice_to_have: List[str] = Field(default_factory=list)
    responsibilities: List[str] = Field(default_factory=list)
    summary: Optional[str] = ""


class JobResponse(BaseModel):
    """API 返回的岗位信息"""
    id: str
    title: str
    department: Optional[str] = ""
    level_required: Optional[str] = ""
    salary_range: Optional[str] = ""
    status: str
    parsed_data: Optional[JDParsed] = None
    created_at: Optional[datetime] = None
