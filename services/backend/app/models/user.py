"""
用户 / 认证 Pydantic 数据模型
"""

from typing import Optional
from pydantic import BaseModel


class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    username: str
    role: str
    department: str


class UserCreateRequest(BaseModel):
    username: str
    password: str
    role: str = "HR"
    department: Optional[str] = ""


class UserResponse(BaseModel):
    id: str
    username: str
    role: str
    department: str
    is_active: bool
