from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc, or_, case
from backend_fastapi.core.deps import get_db, get_current_user, is_super_admin
from backend_fastapi.models.sys_models import SysUser, SysUserRole, SysRole, SysUserPost, SysPost, SysUserDept, SysDept
from backend_fastapi.routes.SystemManager.schemas import UserCreate, UserUpdate, UserResponse
from backend_fastapi.utils.LogManeger import log_info
from typing import List, Optional
from werkzeug.security import generate_password_hash
from backend_fastapi.core.redis_client import clear_user_permissions_cache

router = APIRouter(tags=["用户管理"])

@router.get("/list")
async def list_users(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1),
    username: Optional[str] = None,
    mobile: Optional[str] = None,
    status: Optional[int] = None,
    dept_id: Optional[int] = None,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    try:
        stmt = select(SysUser).outerjoin(SysDept, SysUser.dept_id == SysDept.dept_id).where(SysUser.del_flag == 0)
        
        if username:
            stmt = stmt.where(SysUser.username.like(f"%{username}%"))
        if mobile:
            stmt = stmt.where(SysUser.mobile.like(f"%{mobile}%"))
        if status is not None:
            stmt = stmt.where(SysUser.status == status)
        if dept_id:
            # Find all children depts
            # For simplicity, just exact match or logic for children
            # Here assuming exact match or we need a recursive query for children.
            # Let's stick to exact match for now or use the provided dept_id
            stmt = stmt.where(SysUser.dept_id == dept_id)
            
        stmt = stmt.order_by(
            case((SysUser.username == 'admin', 0), else_=1),
            SysUser.user_id.asc()
        )
        
        # Pagination
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total_result = await db.execute(count_stmt)
        total = total_result.scalar() or 0
        
        stmt = stmt.offset((page - 1) * page_size).limit(page_size)
        result = await db.execute(stmt)
        users = result.scalars().all()
        
        user_list = []
        for u in users:
            u_dict = u.to_dict()
            
            # Fetch all depts for the user
            stmt_user_dept = select(SysDept).join(SysUserDept, SysDept.dept_id == SysUserDept.dept_id).where(SysUserDept.user_id == u.user_id)
            dept_res = await db.execute(stmt_user_dept)
            depts = dept_res.scalars().all()
            
            # Fallback to sys_user.dept_id if no entries in sys_user_dept
            if not depts and u.dept_id:
                single_dept_res = await db.execute(select(SysDept).where(SysDept.dept_id == u.dept_id))
                single_dept = single_dept_res.scalar_one_or_none()
                if single_dept:
                    depts = [single_dept]
            
            u_dict['depts'] = [d.to_dict() for d in depts]
            
            # Keep backward compatibility for 'dept' key (use the first one)
            if depts:
                u_dict['dept'] = depts[0].to_dict()
            else:
                u_dict['dept'] = None
            
            # Fetch roles for display (optional, but good for list)
            roles_res = await db.execute(select(SysRole).join(SysUserRole, SysRole.role_id == SysUserRole.role_id).where(SysUserRole.user_id == u.user_id))
            u_dict['roles'] = [r.to_dict() for r in roles_res.scalars().all()]
            
            user_list.append(u_dict)
            
        return {
            'code': 200,
            'msg': 'Success',
            'data': {
                'list': user_list,
                'total': total,
                'page': page,
                'page_size': page_size
            }
        }
    except Exception as e:
        log_info(f"List users error: {str(e)}")
        return {'code': 500, 'msg': str(e)}

@router.get("/{user_id}")
async def get_user(
    user_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    try:
        stmt = select(SysUser).where(SysUser.user_id == user_id, SysUser.del_flag == 0)
        result = await db.execute(stmt)
        user = result.scalar_one_or_none()
        
        if not user:
            return {'code': 404, 'msg': 'User not found'}
            
        data = user.to_dict()
        
        # Get Roles
        stmt_roles = select(SysRole.role_id).join(SysUserRole, SysRole.role_id == SysUserRole.role_id).where(SysUserRole.user_id == user_id)
        res_roles = await db.execute(stmt_roles)
        data['role_ids'] = res_roles.scalars().all()
        
        # Get Posts
        stmt_posts = select(SysPost.post_id).join(SysUserPost, SysPost.post_id == SysUserPost.post_id).where(SysUserPost.user_id == user_id)
        res_posts = await db.execute(stmt_posts)
        data['post_ids'] = res_posts.scalars().all()
        
        # Get Depts
        stmt_dept = select(SysUserDept.dept_id).where(SysUserDept.user_id == user_id)
        res_dept = await db.execute(stmt_dept)
        data['dept_ids'] = res_dept.scalars().all()
        # Fallback to sys_user.dept_id if SysUserDept is empty but user has a primary dept
        if not data['dept_ids'] and user.dept_id:
            data['dept_ids'] = [user.dept_id]
        
        return {'code': 200, 'msg': 'Success', 'data': data}
    except Exception as e:
        return {'code': 500, 'msg': str(e)}

@router.post("/")
async def create_user(
    user_in: UserCreate,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    try:
        # Check username exists
        stmt = select(SysUser).where(SysUser.username == user_in.username, SysUser.del_flag == 0)
        res = await db.execute(stmt)
        if res.scalar_one_or_none():
            return {'code': 400, 'msg': f"Username {user_in.username} already exists"}
            
        hashed_password = generate_password_hash(user_in.password)
        
        new_user = SysUser(
            username=user_in.username,
            password=hashed_password,
            nickname=user_in.nickname,
            email=user_in.email,
            mobile=user_in.mobile,
            gender=user_in.gender,
            status=user_in.status,
            remark=user_in.remark,
            dept_id=user_in.dept_ids[0] if user_in.dept_ids else None, # Set primary FK
            create_by=current_user.username
        )
        
        if user_in.post_ids:
            new_user.post_id = user_in.post_ids[0] # Set primary post
            
        db.add(new_user)
        await db.commit()
        await db.refresh(new_user)
        
        # Add Roles
        if user_in.role_ids:
            for rid in user_in.role_ids:
                ur = SysUserRole(user_id=new_user.user_id, role_id=rid)
                db.add(ur)
                
        # Add Posts (M:N)
        if user_in.post_ids:
            for pid in user_in.post_ids:
                up = SysUserPost(user_id=new_user.user_id, post_id=pid)
                db.add(up)
                
        # Add Dept (M:N)
        if user_in.dept_ids:
            for did in user_in.dept_ids:
                ud = SysUserDept(user_id=new_user.user_id, dept_id=did)
                db.add(ud)
            
        await db.commit()
        
        return {'code': 200, 'msg': 'User created successfully', 'data': new_user.to_dict()}
    except Exception as e:
        await db.rollback()
        return {'code': 500, 'msg': str(e)}

@router.put("/")
async def update_user(
    user_in: UserUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    try:
        stmt = select(SysUser).where(SysUser.user_id == user_in.user_id, SysUser.del_flag == 0)
        result = await db.execute(stmt)
        user = result.scalar_one_or_none()
        
        if not user:
            return {'code': 404, 'msg': 'User not found'}
            
        if user_in.nickname is not None: user.nickname = user_in.nickname
        if user_in.email is not None: user.email = user_in.email
        if user_in.mobile is not None: user.mobile = user_in.mobile
        if user_in.gender is not None: user.gender = user_in.gender
        if user_in.status is not None: user.status = user_in.status
        if user_in.remark is not None: user.remark = user_in.remark
        if user_in.dept_ids is not None: user.dept_id = user_in.dept_ids[0] if user_in.dept_ids else None
        if user_in.password:
             user.password = generate_password_hash(user_in.password)
             
        if user_in.post_ids:
            user.post_id = user_in.post_ids[0]
             
        user.update_by = current_user.username
        
        # Update Roles
        if user_in.role_ids is not None:
            from sqlalchemy import delete
            await db.execute(delete(SysUserRole).where(SysUserRole.user_id == user.user_id))
            for rid in user_in.role_ids:
                ur = SysUserRole(user_id=user.user_id, role_id=rid)
                db.add(ur)

        # Update Posts
        if user_in.post_ids is not None:
            from sqlalchemy import delete
            await db.execute(delete(SysUserPost).where(SysUserPost.user_id == user.user_id))
            for pid in user_in.post_ids:
                up = SysUserPost(user_id=user.user_id, post_id=pid)
                db.add(up)

        # Update Dept (Legacy -> M:N)
        if user_in.dept_ids is not None:
            from sqlalchemy import delete
            await db.execute(delete(SysUserDept).where(SysUserDept.user_id == user.user_id))
            for did in user_in.dept_ids:
                ud = SysUserDept(user_id=user.user_id, dept_id=did)
                db.add(ud)
            
        await db.commit()
        
        # 清除该用户的权限缓存（因为角色可能发生变更，或者状态发生变更）
        await clear_user_permissions_cache(user.user_id)
        
        return {'code': 200, 'msg': 'User updated successfully'}
    except Exception as e:
        await db.rollback()
        return {'code': 500, 'msg': str(e)}

@router.delete("/{user_id}")
async def delete_user(
    user_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    try:
        stmt = select(SysUser).where(SysUser.user_id == user_id, SysUser.del_flag == 0)
        result = await db.execute(stmt)
        user = result.scalar_one_or_none()
        
        if not user:
            return {'code': 404, 'msg': 'User not found'}

        # 禁止删除拥有超级管理员角色的账号（不依赖 user_id 或 username 硬编码）
        if await is_super_admin(db, user):
            return {'code': 403, 'msg': '超级管理员账号不可删除'}
             
        # Logical delete
        user.del_flag = 1
        user.update_by = current_user.username
        
        await db.commit()
        return {'code': 200, 'msg': 'User deleted successfully'}
    except Exception as e:
        await db.rollback()
        return {'code': 500, 'msg': str(e)}
