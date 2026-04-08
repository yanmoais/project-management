from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc
from backend_fastapi.core.deps import get_db, get_current_user
from backend_fastapi.models.sys_models import SysNotice, SysUser
from backend_fastapi.routes.SystemManager.schemas import NoticeCreate, NoticeUpdate, NoticeResponse
from typing import List, Optional

router = APIRouter(tags=["通知管理"])

@router.get("/list")
async def list_notices(
    notice_title: Optional[str] = None,
    notice_type: Optional[str] = None,
    status: Optional[int] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1),
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    try:
        stmt = select(SysNotice).order_by(desc(SysNotice.create_time))
        
        if notice_title:
            stmt = stmt.where(SysNotice.notice_title.like(f"%{notice_title}%"))
        if notice_type:
            stmt = stmt.where(SysNotice.notice_type == notice_type)
        if status is not None:
            stmt = stmt.where(SysNotice.status == status)
            
        # Pagination
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total_result = await db.execute(count_stmt)
        total = total_result.scalar() or 0
        
        stmt = stmt.offset((page - 1) * page_size).limit(page_size)
        result = await db.execute(stmt)
        notices = result.scalars().all()
        
        return {
            'code': 200,
            'msg': 'Success',
            'data': {
                'list': [n.to_dict() for n in notices],
                'total': total,
                'page': page,
                'page_size': page_size
            }
        }
    except Exception as e:
        return {'code': 500, 'msg': str(e)}

@router.get("/{notice_id}")
async def get_notice(
    notice_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    try:
        stmt = select(SysNotice).where(SysNotice.notice_id == notice_id)
        result = await db.execute(stmt)
        notice = result.scalar_one_or_none()
        
        if not notice:
            return {'code': 404, 'msg': 'Notice not found'}
            
        return {'code': 200, 'msg': 'Success', 'data': notice.to_dict()}
    except Exception as e:
        return {'code': 500, 'msg': str(e)}

@router.post("/")
async def create_notice(
    notice_in: NoticeCreate,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    try:
        new_notice = SysNotice(
            notice_title=notice_in.notice_title,
            notice_type=notice_in.notice_type,
            notice_content=notice_in.notice_content,
            status=notice_in.status,
            remark=notice_in.remark,
            create_by=current_user.username
        )
        db.add(new_notice)
        await db.commit()
        await db.refresh(new_notice)
        return {'code': 200, 'msg': 'Notice created successfully', 'data': new_notice.to_dict()}
    except Exception as e:
        await db.rollback()
        return {'code': 500, 'msg': str(e)}

@router.put("/")
async def update_notice(
    notice_in: NoticeUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    try:
        stmt = select(SysNotice).where(SysNotice.notice_id == notice_in.notice_id)
        result = await db.execute(stmt)
        notice = result.scalar_one_or_none()
        
        if not notice:
            return {'code': 404, 'msg': 'Notice not found'}
            
        if notice_in.notice_title: notice.notice_title = notice_in.notice_title
        if notice_in.notice_type: notice.notice_type = notice_in.notice_type
        if notice_in.notice_content is not None: notice.notice_content = notice_in.notice_content
        if notice_in.status is not None: notice.status = notice_in.status
        if notice_in.remark is not None: notice.remark = notice_in.remark
        
        notice.update_by = current_user.username
        
        await db.commit()
        return {'code': 200, 'msg': 'Notice updated successfully'}
    except Exception as e:
        await db.rollback()
        return {'code': 500, 'msg': str(e)}

@router.delete("/{notice_id}")
async def delete_notice(
    notice_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    try:
        stmt = select(SysNotice).where(SysNotice.notice_id == notice_id)
        result = await db.execute(stmt)
        notice = result.scalar_one_or_none()
        
        if not notice:
            return {'code': 404, 'msg': 'Notice not found'}
            
        await db.delete(notice)
        await db.commit()
        return {'code': 200, 'msg': 'Notice deleted successfully'}
    except Exception as e:
        await db.rollback()
        return {'code': 500, 'msg': str(e)}
