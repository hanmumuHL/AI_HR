"""
候选人 Pydantic 数据模型
"""

from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, Field


class Skill(BaseModel):
    name: str
    category: Optional[str] = "unknown"
    level: Optional[int] = Field(default=3, ge=1, le=5)  # 1-5
    years: Optional[float] = 0.0


class Education(BaseModel):
    school: str
    major: Optional[str] = ""
    degree: str  # bachelor / master / phd
    start_year: Optional[int] = None
    end_year: Optional[int] = None


class Experience(BaseModel):
    company_name: str
    title: str
    start_date: Optional[str] = ""
    end_date: Optional[str] = ""
    description: Optional[str] = ""
    duration_months: Optional[int] = 0
    role: Optional[str] = ""


class Project(BaseModel):
    name: str
    description: Optional[str] = ""
    tech_stack: List[str] = Field(default_factory=list)
    role: Optional[str] = ""


class CandidateBasic(BaseModel):
    name: str
    email: Optional[str] = ""
    phone: Optional[str] = ""
    total_years: Optional[float] = 0.0
    current_level: Optional[str] = ""
    languages: List[str] = Field(default_factory=list)


class CandidateParsed(BaseModel):
    """LLM 结构化提取后的候选人完整模型"""
    basic: CandidateBasic
    skills: List[Skill] = Field(default_factory=list)
    educations: List[Education] = Field(default_factory=list)
    experiences: List[Experience] = Field(default_factory=list)
    projects: List[Project] = Field(default_factory=list)
    summary: Optional[str] = ""


class CandidateResponse(BaseModel):
    """API 返回的候选人信息"""
    id: str
    name: str
    email: Optional[str] = ""
    phone: Optional[str] = ""
    status: str
    total_years: Optional[float] = None
    current_level: Optional[str] = ""
    languages: List[str] = Field(default_factory=list)
    parsed_data: Optional[CandidateParsed] = None
    created_at: Optional[datetime] = None


class ResumeUploadResponse(BaseModel):
    """简历上传响应"""
    candidate_id: str
    resume_id: str
    file_name: str
    status: str
    parsed_data: Optional[CandidateParsed] = None
    message: str = ""
