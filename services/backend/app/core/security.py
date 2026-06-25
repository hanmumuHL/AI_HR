"""
JWT 认证 + RBAC 权限系统
"""

from datetime import datetime, timedelta
from typing import Optional, List
from uuid import uuid4

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel
from loguru import logger

from app.core.config import settings

# ── 密码加密 ──
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# ── Bearer Token ──
security = HTTPBearer(auto_error=False)


# ══════════════════════════════════════════════════════════
# Token / User 模型
# ══════════════════════════════════════════════════════════

class TokenPayload(BaseModel):
    sub: str           # user_id
    role: str          # HR / LEADER / ADMIN
    department: str    # 部门
    jti: str           # JWT ID (用于黑名单)
    exp: int
    type: str = "access"


class CandidateTokenPayload(BaseModel):
    """候选人临时 Token（用于在线答题）"""
    candidate_id: str
    interview_id: str
    jti: str
    exp: int
    type: str = "candidate_access"


class UserInfo(BaseModel):
    user_id: str
    username: str
    role: str
    department: str


def hash_password(password: str) -> str:
    """密码加密"""
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    """验证密码"""
    return pwd_context.verify(plain, hashed)


# ══════════════════════════════════════════════════════════
# JWT 生成与验证
# ══════════════════════════════════════════════════════════

def create_access_token(user_id: str, role: str, department: str) -> str:
    """生成 JWT Access Token"""
    now = datetime.utcnow()
    payload = {
        "sub": user_id,
        "role": role,
        "department": department or "",
        "jti": uuid4().hex,
        "exp": now + timedelta(hours=settings.JWT_EXPIRATION_HOURS),
        "iat": now,
        "type": "access",
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def create_candidate_token(candidate_id: str, interview_id: str, ttl_hours: int = 24) -> str:
    """生成候选人面试 Token（一次性）"""
    now = datetime.utcnow()
    payload = {
        "candidate_id": candidate_id,
        "interview_id": interview_id,
        "jti": uuid4().hex,
        "exp": now + timedelta(hours=ttl_hours),
        "iat": now,
        "type": "candidate_access",
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> TokenPayload:
    """解析 JWT Access Token"""
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
        return TokenPayload(**payload)
    except JWTError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"无效的 Token: {e}",
        )


def decode_candidate_token(token: str) -> CandidateTokenPayload:
    """解析候选人临时 Token"""
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
        if payload.get("type") != "candidate_access":
            raise HTTPException(status_code=401, detail="Token 类型错误")
        return CandidateTokenPayload(**payload)
    except JWTError as e:
        raise HTTPException(status_code=401, detail=f"无效的 Token: {e}")


# ══════════════════════════════════════════════════════════
# FastAPI 依赖注入
# ══════════════════════════════════════════════════════════

async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> UserInfo:
    """从请求中提取当前用户信息（FastAPI Depends）"""
    if credentials is None:
        raise HTTPException(status_code=401, detail="缺少认证 Token")

    token = credentials.credentials
    payload = decode_access_token(token)

    # TODO: Phase 2 检查 Redis 黑名单 (jwt:blacklist:{jti})
    return UserInfo(
        user_id=payload.sub,
        username="",  # 需要通过数据库查询，Phase 1 先留空
        role=payload.role,
        department=payload.department,
    )


def require_roles(*allowed_roles: str):
    """角色权限校验装饰器工厂

    Usage:
        @router.post("/resume/upload")
        async def upload(user: UserInfo = Depends(require_roles("HR", "ADMIN"))):
            ...
    """
    async def role_checker(user: UserInfo = Depends(get_current_user)) -> UserInfo:
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"权限不足，需要角色: {allowed_roles}",
            )
        return user
    return role_checker


# 预定义权限检查组
require_hr = require_roles("HR", "ADMIN")
require_leader = require_roles("LEADER", "HR", "ADMIN")
require_admin = require_roles("ADMIN")
