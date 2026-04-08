from fastapi import APIRouter, Depends, Query, Body
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, and_
from typing import List
from backend_fastapi.db.session import get_db
from backend_fastapi.models.pm_models import PMProjectSpace, PMProjectSpaceMember, PMProjectSpaceDept
from backend_fastapi.models.sys_models import SysUser, SysDept, SysUserDept
from backend_fastapi.core.deps import get_current_user, is_super_admin
from datetime import datetime

router = APIRouter(prefix="/project/space", tags=["项目空间管理"])


# =====================================================================
# 辅助函数
# =====================================================================

async def get_user_dept_ids(db: AsyncSession, current_user: SysUser) -> list:
    """
    获取当前用户所属的所有部门ID列表（主部门 + 多部门关联）
    Args:
        db: 数据库会话
        current_user: 当前登录用户
    Returns:
        用户所属部门ID列表
    """
    dept_ids = set()
    if current_user.dept_id:
        dept_ids.add(current_user.dept_id)
    result = await db.execute(
        select(SysUserDept.dept_id).where(SysUserDept.user_id == current_user.user_id)
    )
    for did in result.scalars().all():
        dept_ids.add(did)
    return list(dept_ids)


async def calc_accessible_space_ids(
    db: AsyncSession,
    current_user: SysUser,
    user_dept_ids: list
) -> set:
    """
    计算当前用户可访问的空间ID集合（三通道合并）
    权限通道说明：
      1. 空间创建者（owner_id == user_id）
      2. 个人成员授权（project_space_member，del_flag=0）
      3. 部门授权（project_space_dept，del_flag=0，部门匹配用户所在部门）
    Args:
        db: 数据库会话
        current_user: 当前登录用户
        user_dept_ids: 用户所属部门ID列表
    Returns:
        可访问的空间ID集合
    """
    # 通道1：用户是空间创建者
    res_owner = await db.execute(
        select(PMProjectSpace.id).where(
            PMProjectSpace.owner_id == current_user.user_id,
            PMProjectSpace.del_flag == 0
        )
    )
    owner_ids = set(res_owner.scalars().all())

    # 通道2：个人成员授权
    res_member = await db.execute(
        select(PMProjectSpaceMember.space_id).where(
            PMProjectSpaceMember.user_id == current_user.user_id,
            PMProjectSpaceMember.del_flag == 0
        )
    )
    member_ids = set(res_member.scalars().all())

    # 通道3：部门授权
    dept_ids_set = set()
    if user_dept_ids:
        res_dept = await db.execute(
            select(PMProjectSpaceDept.space_id).where(
                PMProjectSpaceDept.dept_id.in_(user_dept_ids),
                PMProjectSpaceDept.del_flag == 0
            )
        )
        dept_ids_set = set(res_dept.scalars().all())

    return owner_ids | member_ids | dept_ids_set


# =====================================================================
# 项目空间基础接口
# =====================================================================

@router.get("/list", response_model=None)
async def list_spaces(
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    获取所有项目空间列表（含 is_owner 标记）
    说明：仅返回未逻辑删除（del_flag=0）的空间
    Returns:
        空间列表，含 is_owner 字段（True=当前用户是创建者或超管）
    """
    admin_flag = await is_super_admin(db, current_user)
    stmt = select(PMProjectSpace).where(
        PMProjectSpace.del_flag == 0
    ).order_by(PMProjectSpace.is_default.desc(), PMProjectSpace.create_time.desc())
    result = await db.execute(stmt)
    spaces = result.scalars().all()

    data = []
    for s in spaces:
        d = s.to_dict()
        d['is_owner'] = admin_flag or (s.owner_id == current_user.user_id)
        data.append(d)
    return {"code": 200, "msg": "success", "data": data}


@router.get("/my-spaces", response_model=None)
async def list_my_spaces(
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    获取我可访问的项目空间列表（三通道权限合并）
    权限规则：
      - 超级管理员：返回全量有效空间，is_owner 仍按实际 owner_id 判断
        （超管可见全量空间，但只有自己是创建者的空间才返回 is_owner=True，
         其余空间返回 is_owner=False，前端据此显示"退出"而非"删除"）
      - 普通用户（满足以下任意一条即可访问）：
          1. 自己是空间 owner（创建者）→ is_owner=True
          2. 自己被直接添加为个人成员（project_space_member，del_flag=0）
          3. 自己所在部门被添加为空间部门授权（project_space_dept，del_flag=0）
    Returns:
        当前用户可访问的项目空间列表（含 is_owner 字段）
    """
    admin_flag = await is_super_admin(db, current_user)

    if admin_flag:
        stmt = select(PMProjectSpace).where(
            PMProjectSpace.del_flag == 0
        ).order_by(PMProjectSpace.is_default.desc(), PMProjectSpace.create_time.desc())
        result = await db.execute(stmt)
        spaces = result.scalars().all()
        data = []
        for s in spaces:
            d = s.to_dict()
            # 超管也按实际创建者判断 is_owner，非创建者不得在下拉菜单执行删除操作
            d['is_owner'] = (s.owner_id == current_user.user_id)
            data.append(d)
        return {"code": 200, "msg": "success", "data": data}

    user_dept_ids = await get_user_dept_ids(db, current_user)
    accessible_ids = await calc_accessible_space_ids(db, current_user, user_dept_ids)

    if not accessible_ids:
        return {"code": 200, "msg": "success", "data": []}

    stmt = select(PMProjectSpace).where(
        PMProjectSpace.id.in_(accessible_ids),
        PMProjectSpace.del_flag == 0
    ).order_by(PMProjectSpace.is_default.desc(), PMProjectSpace.create_time.desc())
    result = await db.execute(stmt)
    spaces = result.scalars().all()

    data = []
    for s in spaces:
        d = s.to_dict()
        d['is_owner'] = (s.owner_id == current_user.user_id)
        data.append(d)
    return {"code": 200, "msg": "success", "data": data}


@router.post("/create", response_model=None)
async def create_space(
    name: str = Body(..., embed=True),
    description: str = Body(None, embed=True),
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    创建项目空间
    说明：创建者自动成为空间管理员（role=admin）并加入成员表
    Args:
        name: 空间名称
        description: 空间描述（可选）
    Returns:
        新建的空间信息（含 id）
    """
    new_space = PMProjectSpace(
        name=name,
        description=description,
        owner_id=current_user.user_id,
        create_by=current_user.username,
        status=1,
        del_flag=0
    )
    db.add(new_space)
    await db.flush()
    await db.refresh(new_space)

    member = PMProjectSpaceMember(
        space_id=new_space.id,
        user_id=current_user.user_id,
        role='admin',
        del_flag=0
    )
    db.add(member)
    await db.commit()

    return {"code": 200, "msg": "创建成功", "data": new_space.to_dict()}


@router.put("/update", response_model=None)
async def update_space(
    space_id: int = Body(..., embed=True),
    name: str = Body(None, embed=True),
    description: str = Body(None, embed=True),
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    更新项目空间基本信息
    Args:
        space_id: 空间ID
        name: 空间名称（可选）
        description: 空间描述（可选）
    Returns:
        操作结果
    """
    stmt = select(PMProjectSpace).where(
        PMProjectSpace.id == space_id,
        PMProjectSpace.del_flag == 0
    )
    result = await db.execute(stmt)
    space = result.scalar_one_or_none()
    if not space:
        return {"code": 404, "msg": "空间不存在"}

    if name:
        space.name = name
    if description is not None:
        space.description = description
    space.update_by = current_user.username
    await db.commit()

    return {"code": 200, "msg": "更新成功"}


@router.post("/delete", response_model=None)
async def delete_space(
    space_id: int = Body(..., embed=True),
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    逻辑删除项目空间
    权限规则：仅空间创建者（owner_id）方可删除，超级管理员若非创建者同样不得删除。
    非创建者请使用"退出空间"接口（/member/remove）。
    Args:
        space_id: 空间ID
    Returns:
        操作结果
    """
    stmt = select(PMProjectSpace).where(
        PMProjectSpace.id == space_id,
        PMProjectSpace.del_flag == 0
    )
    result = await db.execute(stmt)
    space = result.scalar_one_or_none()
    if not space:
        return {"code": 404, "msg": "空间不存在"}

    # 严格校验：仅空间创建者可删除，超管若非创建者亦无权删除
    if space.owner_id != current_user.user_id:
        return {"code": 403, "msg": "无权限删除该空间，仅空间创建者可执行删除操作"}

    space.del_flag = 1
    space.update_by = current_user.username
    await db.commit()

    return {"code": 200, "msg": "删除成功"}


# =====================================================================
# 个人成员管理接口
# =====================================================================

@router.get("/members", response_model=None)
async def list_space_members(
    space_id: int = Query(..., description="项目空间ID"),
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    获取空间个人成员列表（仅含 del_flag=0 的有效成员）
    Args:
        space_id: 项目空间ID
    Returns:
        含用户姓名、用户名、角色、加入时间的成员列表
    """
    stmt = (
        select(PMProjectSpaceMember, SysUser)
        .join(SysUser, PMProjectSpaceMember.user_id == SysUser.user_id)
        .where(
            PMProjectSpaceMember.space_id == space_id,
            PMProjectSpaceMember.del_flag == 0
        )
    )
    result = await db.execute(stmt)
    rows = result.all()

    data = []
    for member, user in rows:
        m_dict = member.to_dict()
        m_dict['user_name'] = user.nickname or user.username
        m_dict['username'] = user.username
        m_dict['avatar'] = user.avatar
        data.append(m_dict)

    return {"code": 200, "msg": "success", "data": data}


@router.post("/member/add", response_model=None)
async def add_space_member(
    space_id: int = Body(..., embed=True),
    user_ids: List[int] = Body(..., embed=True),
    role: str = Body('member', embed=True),
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    添加个人成员到项目空间
    逻辑：已存在且 del_flag=0 的成员跳过；曾被逻辑删除（del_flag=1）的成员恢复
    Args:
        space_id: 项目空间ID
        user_ids: 待添加的用户ID列表
        role: 角色（member/admin），默认 member
    Returns:
        成功添加或恢复的成员数量
    """
    count = 0
    for uid in user_ids:
        result = await db.execute(
            select(PMProjectSpaceMember).where(
                PMProjectSpaceMember.space_id == space_id,
                PMProjectSpaceMember.user_id == uid
            )
        )
        existing = result.scalar_one_or_none()

        if existing:
            if existing.del_flag == 1:
                existing.del_flag = 0
                existing.role = role
                existing.join_time = datetime.now()
                count += 1
        else:
            db.add(PMProjectSpaceMember(
                space_id=space_id,
                user_id=uid,
                role=role,
                del_flag=0
            ))
            count += 1

    await db.commit()
    return {"code": 200, "msg": f"成功添加 {count} 名成员"}


@router.post("/member/remove", response_model=None)
async def remove_space_member(
    space_id: int = Body(..., embed=True),
    user_id: int = Body(..., embed=True),
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    从项目空间移除个人成员（逻辑删除，del_flag=1）
    Args:
        space_id: 项目空间ID
        user_id: 待移除的用户ID
    Returns:
        操作结果
    """
    await db.execute(
        update(PMProjectSpaceMember).where(
            PMProjectSpaceMember.space_id == space_id,
            PMProjectSpaceMember.user_id == user_id,
            PMProjectSpaceMember.del_flag == 0
        ).values(del_flag=1)
    )
    await db.commit()
    return {"code": 200, "msg": "移除成功"}


# =====================================================================
# 部门授权管理接口
# =====================================================================

@router.get("/dept-permissions", response_model=None)
async def get_space_dept_permissions(
    space_id: int = Query(..., description="项目空间ID"),
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    获取项目空间已授权的部门列表（仅含 del_flag=0 的有效记录）
    Args:
        space_id: 项目空间ID
    Returns:
        已授权部门列表（含 dept_id、dept_name、parent_id 等字段）
    """
    stmt = (
        select(PMProjectSpaceDept, SysDept)
        .join(SysDept, PMProjectSpaceDept.dept_id == SysDept.dept_id)
        .where(
            PMProjectSpaceDept.space_id == space_id,
            PMProjectSpaceDept.del_flag == 0
        )
    )
    result = await db.execute(stmt)
    rows = result.all()

    data = []
    for psd, dept in rows:
        data.append({
            'id': psd.id,
            'space_id': psd.space_id,
            'dept_id': psd.dept_id,
            'dept_name': dept.dept_name,
            'dept_sort': dept.dept_sort,
            'parent_id': dept.parent_id,
            'create_time': psd.create_time.strftime('%Y-%m-%d %H:%M:%S') if psd.create_time else None,
        })
    return {"code": 200, "msg": "success", "data": data}


@router.post("/dept/add", response_model=None)
async def add_space_dept(
    space_id: int = Body(..., embed=True, description="项目空间ID"),
    dept_ids: List[int] = Body(..., embed=True, description="待授权的部门ID列表"),
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    为项目空间批量添加部门授权
    逻辑：已存在且 del_flag=0 的记录跳过；曾被移除（del_flag=1）的记录恢复
    Args:
        space_id: 项目空间ID
        dept_ids: 待授权的部门ID列表
    Returns:
        成功添加或恢复的部门授权数量
    """
    space = await db.scalar(
        select(PMProjectSpace).where(
            PMProjectSpace.id == space_id,
            PMProjectSpace.del_flag == 0
        )
    )
    if not space:
        return {"code": 404, "msg": "项目空间不存在"}

    count = 0
    for dept_id in dept_ids:
        result = await db.execute(
            select(PMProjectSpaceDept).where(
                PMProjectSpaceDept.space_id == space_id,
                PMProjectSpaceDept.dept_id == dept_id
            )
        )
        existing = result.scalar_one_or_none()

        if existing:
            if existing.del_flag == 1:
                existing.del_flag = 0
                existing.create_by = current_user.username
                existing.create_time = datetime.now()
                count += 1
        else:
            db.add(PMProjectSpaceDept(
                space_id=space_id,
                dept_id=dept_id,
                create_by=current_user.username,
                del_flag=0
            ))
            count += 1

    await db.commit()
    return {"code": 200, "msg": f"成功添加 {count} 个部门授权"}


@router.post("/dept/remove", response_model=None)
async def remove_space_dept(
    space_id: int = Body(..., embed=True, description="项目空间ID"),
    dept_id: int = Body(..., embed=True, description="待移除的部门ID"),
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    从项目空间移除部门授权（逻辑删除，del_flag=1）
    Args:
        space_id: 项目空间ID
        dept_id: 待移除的部门ID
    Returns:
        操作结果
    """
    await db.execute(
        update(PMProjectSpaceDept).where(
            PMProjectSpaceDept.space_id == space_id,
            PMProjectSpaceDept.dept_id == dept_id,
            PMProjectSpaceDept.del_flag == 0
        ).values(del_flag=1)
    )
    await db.commit()
    return {"code": 200, "msg": "移除部门授权成功"}


@router.post("/dept-permissions/set", response_model=None)
async def set_space_dept_permissions(
    space_id: int = Body(..., embed=True, description="项目空间ID"),
    dept_ids: List[int] = Body(..., embed=True, description="授权部门ID列表（全量替换）"),
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    设置项目空间的部门授权（全量替换方式）
    逻辑：先将现有记录全部逻辑删除（del_flag=1），再批量插入新配置
    Args:
        space_id: 项目空间ID
        dept_ids: 全量授权部门ID列表
    Returns:
        操作结果
    """
    space = await db.scalar(
        select(PMProjectSpace).where(
            PMProjectSpace.id == space_id,
            PMProjectSpace.del_flag == 0
        )
    )
    if not space:
        return {"code": 404, "msg": "项目空间不存在"}

    await db.execute(
        update(PMProjectSpaceDept).where(
            PMProjectSpaceDept.space_id == space_id,
            PMProjectSpaceDept.del_flag == 0
        ).values(del_flag=1)
    )

    for dept_id in dept_ids:
        db.add(PMProjectSpaceDept(
            space_id=space_id,
            dept_id=dept_id,
            create_by=current_user.username,
            del_flag=0
        ))

    await db.commit()
    return {"code": 200, "msg": f"空间部门权限配置成功，共授权 {len(dept_ids)} 个部门"}


@router.get("/dept-tree", response_model=None)
async def get_dept_tree_for_space(
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    获取全量部门平铺列表（供前端构建树形结构，用于部门授权选择弹窗）
    Returns:
        全量启用状态的部门列表（含 dept_id、dept_name、parent_id 等字段）
    """
    result = await db.execute(
        select(SysDept).where(SysDept.status == 1).order_by(SysDept.dept_sort)
    )
    depts = result.scalars().all()
    return {"code": 200, "msg": "success", "data": [d.to_dict() for d in depts]}
