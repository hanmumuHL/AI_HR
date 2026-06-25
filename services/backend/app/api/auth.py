"""
认证 API: 登录 / 刷新 / 获取当前用户
"""

from fastapi import APIRouter, Depends, HTTPException, status
from loguru import logger

from app.core.security import (
    get_current_user, require_admin,
    hash_password, verify_password, create_access_token,
    UserInfo,
)
from app.models.user import LoginRequest, LoginResponse, UserCreateRequest, UserResponse

router = APIRouter()


# 占位用户存储 (Phase 1 硬编码，后续换 DB)
# 密码: admin123 / hr123 / leader123
_MOCK_USERS_DATA = {
    "admin": {"id": "admin-001", "role": "ADMIN", "department": "技术部", "pw": "admin123"},
    "hr": {"id": "hr-001", "role": "HR", "department": "人力资源部", "pw": "hr123"},
    "leader": {"id": "leader-001", "role": "LEADER", "department": "技术部", "pw": "leader123"},
}

# 延迟 hash 避免模块加载时 bcrypt 未就绪
_MOCK_USERS = None


def _get_mock_users():
    global _MOCK_USERS
    if _MOCK_USERS is None:
        _MOCK_USERS = {}
        for uname, data in _MOCK_USERS_DATA.items():
            _MOCK_USERS[uname] = {
                "id": data["id"],
                "username": uname,
                "password_hash": hash_password(data["pw"]),
                "role": data["role"],
                "department": data["department"],
            }
    return _MOCK_USERS


@router.post("/login", response_model=LoginResponse)
async def login(req: LoginRequest):
    """用户登录"""
    user = _get_mock_users().get(req.username)
    if not user or not verify_password(req.password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误",
        )

    token = create_access_token(user["id"], user["role"], user["department"])
    logger.info(f"✅ 用户登录: {req.username} [{user['role']}]")

    return LoginResponse(
        access_token=token,
        user_id=user["id"],
        username=user["username"],
        role=user["role"],
        department=user["department"],
    )


@router.get("/me", response_model=UserInfo)
async def get_me(user: UserInfo = Depends(get_current_user)):
    """获取当前用户信息"""
    return user


@router.post("/refresh")
async def refresh_token(user: UserInfo = Depends(get_current_user)):
    """刷新 Token"""
    token = create_access_token(user.user_id, user.role, user.department)
    return {"access_token": token, "token_type": "bearer"}


# ══════════════════════════════════════════════════════════
# 用户管理 (仅 Admin)
# ══════════════════════════════════════════════════════════

@router.post("/users", response_model=UserResponse)
async def create_user(
    req: UserCreateRequest,
    user: UserInfo = Depends(require_admin),
):
    """创建用户"""
    # TODO: Phase 2 对接 MySQL users 表
    return UserResponse(
        id="new-user-id",
        username=req.username,
        role=req.role,
        department=req.department or "",
        is_active=True,
    )
