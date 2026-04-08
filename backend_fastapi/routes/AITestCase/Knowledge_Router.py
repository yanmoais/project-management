# -*- coding: utf-8 -*-
"""
AI 知识库管理 — 路由
处理知识库文档的上传、列表查询、删除、同步等操作
"""

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, Form
from sqlalchemy.ext.asyncio import AsyncSession
from backend_fastapi.db.session import get_db
from backend_fastapi.core.deps import get_current_user
from backend_fastapi.models.sys_models import SysUser
from backend_fastapi.services.AITestCase.knowledge_service import KnowledgeService
from typing import Optional
import logging

logger = logging.getLogger(__name__)

router = APIRouter(tags=["AI知识库管理"])


@router.get("/tree")
async def get_knowledge_tree(
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    获取知识库文档树形结构（按文档类型和项目分组）
    用于上下文配置面板的层级多选
    参数：
        db (AsyncSession): 数据库会话
        current_user (SysUser): 当前登录用户
    返回：
        dict: 按 doc_type 分组的树形结构数据
    """
    try:
        service = KnowledgeService()
        result = await service.get_knowledge_tree(db=db)
        return {"code": 200, "msg": "查询成功", "data": result}
    except Exception as e:
        logger.error(f"获取知识库树形结构失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取知识库树形结构失败: {str(e)}")


@router.get("/list")
async def get_knowledge_docs(
    project_id: Optional[int] = None,
    doc_type: Optional[str] = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    获取知识库文档列表
    参数：
        project_id (int, optional): 项目ID
        doc_type (str, optional): 文档类型过滤（可选）
        page (int): 页码
        page_size (int): 每页数量
        db (AsyncSession): 数据库会话
        current_user (SysUser): 当前登录用户
    返回：
        dict: 分页文档列表
    """
    try:
        service = KnowledgeService()
        result = await service.get_documents(
            db=db,
            project_id=project_id,
            doc_type=doc_type,
            page=page,
            page_size=page_size
        )
        return {"code": 200, "msg": "查询成功", "data": result}
    except Exception as e:
        logger.error(f"获取知识库文档列表失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取知识库文档列表失败: {str(e)}")


@router.post("/upload")
async def upload_document(
    project_id: int = Form(...),
    doc_type: str = Form(...),
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    上传知识库文档
    参数：
        project_id (int): 项目ID
        doc_type (str): 文档类型
        file (UploadFile): 上传的文件
        db (AsyncSession): 数据库会话
        current_user (SysUser): 当前登录用户
    返回：
        dict: 上传结果（包含文档ID）
    """
    try:
        service = KnowledgeService()
        result = await service.upload_document(
            db=db,
            project_id=project_id,
            doc_type=doc_type,
            file=file,
            user_name=current_user.nickname or current_user.username
        )
        return {"code": 200, "msg": "上传成功", "data": result}
    except Exception as e:
        logger.error(f"上传知识库文档失败: {e}")
        raise HTTPException(status_code=500, detail=f"上传知识库文档失败: {str(e)}")


@router.delete("/{doc_id}")
async def delete_document(
    doc_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    删除知识库文档（软删除）
    参数：
        doc_id (int): 文档ID
        db (AsyncSession): 数据库会话
        current_user (SysUser): 当前登录用户
    返回：
        dict: 删除结果
    """
    try:
        service = KnowledgeService()
        await service.delete_document(db=db, doc_id=doc_id)
        return {"code": 200, "msg": "删除成功"}
    except Exception as e:
        logger.error(f"删除知识库文档失败: {e}")
        raise HTTPException(status_code=500, detail=f"删除知识库文档失败: {str(e)}")


@router.post("/sync")
async def sync_knowledge(
    project_id: int = Query(...),
    doc_type: Optional[str] = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    手动触发知识库同步（将平台数据同步到 Dify 知识库）
    参数：
        project_id (int): 项目ID
        doc_type (str): 同步的文档类型（可选，不传则同步全部类型）
        db (AsyncSession): 数据库会话
        current_user (SysUser): 当前登录用户
    返回：
        dict: 同步结果
    """
    try:
        service = KnowledgeService()
        result = await service.sync_knowledge(
            db=db,
            project_id=project_id,
            doc_type=doc_type
        )
        return {"code": 200, "msg": "同步任务已提交", "data": result}
    except Exception as e:
        logger.error(f"触发知识库同步失败: {e}")
        raise HTTPException(status_code=500, detail=f"触发知识库同步失败: {str(e)}")
