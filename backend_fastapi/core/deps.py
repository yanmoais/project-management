from typing import Generator, Optional, Callable
from fastapi import Depends, HTTPException, status, Header
from jose import jwt, JWTError
from sqlalchemy.ext.asyncio import AsyncSession
from backend_fastapi.db.session import AsyncSessionLocal
from backend_fastapi.core.config import settings
from backend_fastapi.models.sys_models import SysUser, SysUserRole, SysRoleMenu, SysMenu, SysRole
from sqlalchemy import select
from backend_fastapi.core.redis_client import get_user_permissions_from_cache, set_user_permissions_to_cache

async def get_db() -> Generator:
    """
    获取数据库会话依赖
    """
    async with AsyncSessionLocal() as session:
        yield session

async def get_current_user(
    authorization: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db)
) -> SysUser:
    """
    获取当前登录用户
    解析 Authorization Header (Bearer <token>)
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    if not authorization:
        raise credentials_exception
        
    try:
        scheme, token = authorization.split()
        if scheme.lower() != 'bearer':
            raise credentials_exception
            
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id: int = payload.get("user_id")
        if user_id is None:
            raise credentials_exception
    except (JWTError, ValueError):
        raise credentials_exception
        
    # 查询用户
    result = await db.execute(select(SysUser).where(SysUser.user_id == user_id, SysUser.del_flag == 0))
    user = result.scalar_one_or_none()
    
    if user is None:
        raise credentials_exception

    # 检查用户状态是否被禁用 (1: 禁用)
    if user.status == 1:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled"
        )
        
    return user

async def is_super_admin(db: AsyncSession, user: SysUser) -> bool:
    """
    判断指定用户是否为超级管理员
    通过检查用户是否绑定了 role_key='admin' 且处于启用状态的角色来判断，
    不依赖任何硬编码的 user_id 或 username 字符串。
    Args:
        db   (AsyncSession): 异步数据库会话
        user (SysUser)     : 待判断的用户 ORM 对象
    Returns:
        bool: True 表示该用户是超级管理员
    """
    stmt = (
        select(SysRole.role_id)
        .join(SysUserRole, SysUserRole.role_id == SysRole.role_id)
        .where(
            SysUserRole.user_id == user.user_id,
            SysRole.role_key == 'admin',
            SysRole.status == 1
        )
        .limit(1)
    )
    result = await db.execute(stmt)
    return result.scalar_one_or_none() is not None


async def get_user_permissions(user: SysUser, db: AsyncSession) -> set:
    """
    获取用户的权限标识集合，带 Redis 缓存。

    判断逻辑：
    - 若用户拥有 role_key='admin' 的超级管理员角色，直接返回 {"*:*:*"}，跳过菜单查询。
    - 否则从 sys_role_menu -> sys_menu 联表查询用户实际拥有的 menu_key 集合。
    - 查询结果写入 Redis 缓存（TTL=3600s），下次直接读缓存。

    参数:
        user (SysUser): 当前登录用户 ORM 对象
        db   (AsyncSession): 异步数据库会话

    返回:
        set: 权限标识字符串集合，超管为 {"*:*:*"}
    """
    # 优先从 Redis 缓存读取，命中则直接返回
    cached_permissions = await get_user_permissions_from_cache(user.user_id)
    if cached_permissions is not None:
        return cached_permissions

    # -------- 缓存未命中，从数据库重新计算权限 --------

    # 通过公用函数判断是否为超级管理员（role_key='admin'，不依赖 user_id 硬编码）
    if await is_super_admin(db, user):
        # 超级管理员：赋予全局通配权限
        permissions = {"*:*:*"}
    else:
        # 普通角色：通过 角色-菜单 关联表查询实际权限标识
        stmt = (
            select(SysMenu.menu_key)
            .join(SysRoleMenu, SysRoleMenu.menu_id == SysMenu.menu_id)
            .join(SysUserRole, SysUserRole.role_id == SysRoleMenu.role_id)
            .join(SysRole, SysRole.role_id == SysUserRole.role_id)
            .where(
                SysUserRole.user_id == user.user_id,
                SysMenu.status == 1,          # 菜单必须启用
                SysMenu.menu_key.is_not(None),
                SysMenu.menu_key != '',
                SysRole.status == 1           # 角色必须启用
            )
        )
        result = await db.execute(stmt)
        permissions = set(result.scalars().all())

    # 将最新权限写入 Redis 缓存，TTL=3600s
    await set_user_permissions_to_cache(user.user_id, permissions)
    return permissions

def check_permission(permission_key: str) -> Callable:
    """
    权限校验依赖项工厂
    """
    async def permission_dependency(
        current_user: SysUser = Depends(get_current_user),
        db: AsyncSession = Depends(get_db)
    ) -> SysUser:
        # 获取用户权限
        permissions = await get_user_permissions(current_user, db)
        
        # 判断是否有特权或具体权限
        if "*:*:*" in permissions or permission_key in permissions:
            return current_user
            
        # 无权限
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Permission denied: Requires '{permission_key}'"
        )
        
    return permission_dependency
