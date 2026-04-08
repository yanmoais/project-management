"""
项目空间权限过滤工具模块

职责：提供基于"项目空间→归属项目"链路的权限过滤公共函数，
      供工作台、需求管理、质量管理等各模块统一复用，避免重复实现。

权限链路说明：
  项目空间（配置人员/部门）
      └── 归属项目（pm_project.space_id）
              └── 需求 / 子需求 / 任务 / 缺陷 / 测试计划 / 测试用例
"""

from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from backend_fastapi.models.pm_models import (
    PMProject,
    PMProjectSpace,
    PMProjectSpaceMember,
    PMProjectSpaceDept,
)
from backend_fastapi.models.sys_models import SysUser, SysUserDept
from backend_fastapi.core.deps import is_super_admin


async def calc_accessible_project_ids(
    db: AsyncSession,
    current_user: SysUser,
) -> Optional[List[int]]:
    """
    计算当前用户通过项目空间权限链路可访问的项目ID列表。

    权限链路：项目空间三通道 → 归属项目（pm_project.space_id）
    三通道说明：
      1. 空间创建者（project_space.owner_id == 当前用户ID）
      2. 个人成员授权（project_space_member，del_flag=0）
      3. 部门授权（project_space_dept，del_flag=0，部门与用户所在部门匹配）

    Args:
        db: 主数据库会话（AsyncSession）
        current_user: 当前登录用户对象（SysUser）

    Returns:
        None  → 超级管理员，全量无限制
        []    → 普通用户，没有任何可访问的空间/项目
        [...]  → 普通用户可访问的项目ID列表
    """
    # 超级管理员不做任何限制，直接返回 None
    if await is_super_admin(db, current_user):
        return None

    # ----------------------------------------------------------------
    # 第一步：获取当前用户所属的所有部门ID（主部门 + 多部门关联）
    # ----------------------------------------------------------------
    dept_ids: set = set()
    if current_user.dept_id:
        dept_ids.add(current_user.dept_id)
    extra_depts = await db.execute(
        select(SysUserDept.dept_id).where(SysUserDept.user_id == current_user.user_id)
    )
    for did in extra_depts.scalars().all():
        dept_ids.add(did)
    user_dept_ids = list(dept_ids)

    # ----------------------------------------------------------------
    # 第二步：三通道合并，计算可访问的空间ID集合
    # ----------------------------------------------------------------
    # 通道1：空间创建者
    res_owner = await db.execute(
        select(PMProjectSpace.id).where(
            PMProjectSpace.owner_id == current_user.user_id,
            PMProjectSpace.del_flag == 0,
        )
    )
    accessible_space_ids: set = set(res_owner.scalars().all())

    # 通道2：个人成员授权
    res_member = await db.execute(
        select(PMProjectSpaceMember.space_id).where(
            PMProjectSpaceMember.user_id == current_user.user_id,
            PMProjectSpaceMember.del_flag == 0,
        )
    )
    accessible_space_ids |= set(res_member.scalars().all())

    # 通道3：部门授权
    if user_dept_ids:
        res_dept = await db.execute(
            select(PMProjectSpaceDept.space_id).where(
                PMProjectSpaceDept.dept_id.in_(user_dept_ids),
                PMProjectSpaceDept.del_flag == 0,
            )
        )
        accessible_space_ids |= set(res_dept.scalars().all())

    # 无任何可访问空间，提前返回空列表
    if not accessible_space_ids:
        return []

    # ----------------------------------------------------------------
    # 第三步：通过可访问的空间ID，查询对应的项目ID列表
    # ----------------------------------------------------------------
    res_projects = await db.execute(
        select(PMProject.project_id).where(
            PMProject.space_id.in_(accessible_space_ids),
            PMProject.del_flag == 0,
        )
    )
    return list(res_projects.scalars().all())

