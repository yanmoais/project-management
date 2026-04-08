# -*- coding: utf-8 -*-
"""
AI 知识库管理服务
处理知识库文档的上传、列表查询、删除、同步到 Dify 等业务逻辑
"""

import os
import logging
from datetime import datetime
from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc, and_
from fastapi import UploadFile
from backend_fastapi.models.ai_testcase_models import AIKnowledgeDocument
from backend_fastapi.models.pm_models import PMProject
from backend_fastapi.services.AITestCase.dify_agent_service import DifyAgentService
from backend_fastapi.core.config import settings

logger = logging.getLogger(__name__)

# 知识库文档存储目录
KNOWLEDGE_UPLOAD_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "static", "knowledge"
)


class KnowledgeService:
    """
    知识库管理服务
    负责文档上传、列表查询、删除、与 Dify 同步等操作
    """

    def __init__(self):
        """
        初始化服务
        """
        self.dify_service = DifyAgentService()
        # 确保上传目录存在
        os.makedirs(KNOWLEDGE_UPLOAD_DIR, exist_ok=True)

    def _get_dataset_id(self, doc_type: str) -> str:
        """
        根据文档类型获取对应的 Dify 数据集ID
        参数：
            doc_type (str): 文档类型
        返回：
            str: Dify 数据集ID
        """
        dataset_map = {
            "requirement": settings.DIFY_DATASET_REQUIREMENT,
            "api_doc": settings.DIFY_DATASET_API_DOC,
            "test_case": settings.DIFY_DATASET_TEST_CASE,
            "defect": settings.DIFY_DATASET_DEFECT,
            "manual": settings.DIFY_DATASET_STANDARD,
        }
        return dataset_map.get(doc_type, settings.DIFY_DATASET_STANDARD)

    async def get_knowledge_tree(self, db: AsyncSession) -> dict:
        """
        获取知识库文档树形结构（按文档类型和项目分组）
        参数：
            db (AsyncSession): 数据库会话
        返回：
            dict: 按 doc_type 分组、每个类型下按项目分组的树形数据
        """
        # 查询所有未删除的文档
        result = await db.execute(
            select(AIKnowledgeDocument)
            .where(AIKnowledgeDocument.del_flag == 0)
            .order_by(AIKnowledgeDocument.project_id, AIKnowledgeDocument.doc_type)
        )
        docs = result.scalars().all()

        # 收集所有涉及的 project_id
        project_ids = list(set(d.project_id for d in docs if d.project_id))

        # 批量查询项目名称
        project_name_map = {}
        if project_ids:
            proj_result = await db.execute(
                select(PMProject.project_id, PMProject.project_name)
                .where(PMProject.project_id.in_(project_ids))
            )
            for row in proj_result:
                project_name_map[row.project_id] = row.project_name

        # 按 doc_type -> project_id 分组
        grouped = {}
        for doc in docs:
            doc_type = doc.doc_type
            if doc_type not in grouped:
                grouped[doc_type] = {}
            pid = doc.project_id
            if pid not in grouped[doc_type]:
                grouped[doc_type][pid] = []
            grouped[doc_type][pid].append({
                "doc_id": doc.doc_id,
                "doc_name": doc.doc_name,
                "sync_status": doc.sync_status
            })

        # 构建前端所需的树形结构
        tree = {}
        for doc_type, projects in grouped.items():
            children = []
            for pid, doc_list in projects.items():
                children.append({
                    "project_id": pid,
                    "project_name": project_name_map.get(pid, f"项目{pid}"),
                    "docs": doc_list
                })
            tree[doc_type] = children

        return tree

    async def get_documents(
        self,
        db: AsyncSession,
        project_id: Optional[int] = None,
        doc_type: Optional[str] = None,
        page: int = 1,
        page_size: int = 20
    ) -> dict:
        """
        获取知识库文档列表（分页）
        参数：
            db (AsyncSession): 数据库会话
            project_id (int, optional): 项目ID
            doc_type (str): 文档类型过滤（可选）
            page (int): 页码
            page_size (int): 每页数量
        返回：
            dict: 包含 items（文档列表）和 total（总数）
        """
        conditions = [
            AIKnowledgeDocument.del_flag == 0
        ]
        if project_id:
            conditions.append(AIKnowledgeDocument.project_id == project_id)
        if doc_type:
            conditions.append(AIKnowledgeDocument.doc_type == doc_type)

        # 查询总数
        count_result = await db.execute(
            select(func.count()).select_from(AIKnowledgeDocument).where(and_(*conditions))
        )
        total = count_result.scalar()

        # 查询分页数据
        offset = (page - 1) * page_size
        result = await db.execute(
            select(AIKnowledgeDocument)
            .where(and_(*conditions))
            .order_by(desc(AIKnowledgeDocument.create_time))
            .offset(offset)
            .limit(page_size)
        )
        docs = result.scalars().all()

        return {
            "items": [d.to_dict() for d in docs],
            "total": total,
            "page": page,
            "page_size": page_size
        }

    async def upload_document(
        self,
        db: AsyncSession,
        project_id: int,
        doc_type: str,
        file: UploadFile,
        user_name: str
    ) -> dict:
        """
        上传知识库文档
        参数：
            db (AsyncSession): 数据库会话
            project_id (int): 项目ID
            doc_type (str): 文档类型
            file (UploadFile): 上传的文件
            user_name (str): 上传人昵称
        返回：
            dict: 包含文档ID和同步状态
        """
        # 保存文件到本地
        file_name = file.filename or "未命名文档"
        # 安全处理：移除路径分隔符，防止路径遍历攻击
        safe_name = os.path.basename(file_name).replace("..", "")
        if not safe_name:
            safe_name = "未命名文档"
        safe_filename = f"{project_id}_{int(datetime.now().timestamp())}_{safe_name}"
        file_path = os.path.join(KNOWLEDGE_UPLOAD_DIR, safe_filename)

        content = await file.read()
        with open(file_path, "wb") as f:
            f.write(content)

        file_size = len(content)

        # 创建数据库记录
        doc = AIKnowledgeDocument(
            project_id=project_id,
            doc_name=file_name,
            doc_type=doc_type,
            file_path=file_path,
            file_size=file_size,
            sync_status="pending",
            create_by=user_name
        )
        db.add(doc)
        await db.commit()
        await db.refresh(doc)

        # 异步同步到 Dify（如果配置了 API Key）
        if settings.DIFY_API_KEY:
            dataset_id = self._get_dataset_id(doc_type)
            if dataset_id:
                doc.sync_status = "syncing"
                await db.commit()
                try:
                    dify_doc_id = await self.dify_service.upload_document_to_knowledge(
                        dataset_id=dataset_id,
                        file_path=file_path,
                        doc_name=file_name
                    )
                    if dify_doc_id:
                        doc.dify_dataset_id = dataset_id
                        doc.dify_document_id = dify_doc_id
                        doc.sync_status = "synced"
                        doc.sync_time = datetime.now()
                    else:
                        doc.sync_status = "failed"
                except Exception as e:
                    logger.error(f"同步文档到 Dify 失败: {e}")
                    doc.sync_status = "failed"
                await db.commit()

        return {
            "doc_id": doc.doc_id,
            "doc_name": doc.doc_name,
            "sync_status": doc.sync_status
        }

    async def delete_document(
        self,
        db: AsyncSession,
        doc_id: int
    ) -> None:
        """
        删除知识库文档（软删除，同时从 Dify 删除）
        参数：
            db (AsyncSession): 数据库会话
            doc_id (int): 文档ID
        返回：
            None
        """
        result = await db.execute(
            select(AIKnowledgeDocument).where(AIKnowledgeDocument.doc_id == doc_id)
        )
        doc = result.scalar_one_or_none()
        if not doc:
            raise ValueError("文档不存在")

        # 如果已同步到 Dify，则从 Dify 删除
        if doc.dify_dataset_id and doc.dify_document_id:
            await self.dify_service.delete_document_from_knowledge(
                dataset_id=doc.dify_dataset_id,
                document_id=doc.dify_document_id
            )

        doc.del_flag = 1
        await db.commit()

    async def sync_knowledge(
        self,
        db: AsyncSession,
        project_id: int,
        doc_type: Optional[str] = None
    ) -> dict:
        """
        手动触发知识库同步
        参数：
            db (AsyncSession): 数据库会话
            project_id (int): 项目ID
            doc_type (str): 文档类型（可选）
        返回：
            dict: 同步结果统计
        """
        conditions = [
            AIKnowledgeDocument.project_id == project_id,
            AIKnowledgeDocument.del_flag == 0,
            AIKnowledgeDocument.sync_status.in_(["pending", "failed"])
        ]
        if doc_type:
            conditions.append(AIKnowledgeDocument.doc_type == doc_type)

        result = await db.execute(
            select(AIKnowledgeDocument).where(and_(*conditions))
        )
        docs = result.scalars().all()

        synced_count = 0
        failed_count = 0

        for doc in docs:
            dataset_id = self._get_dataset_id(doc.doc_type)
            if not dataset_id or not doc.file_path:
                failed_count += 1
                continue

            try:
                doc.sync_status = "syncing"
                await db.commit()

                dify_doc_id = await self.dify_service.upload_document_to_knowledge(
                    dataset_id=dataset_id,
                    file_path=doc.file_path,
                    doc_name=doc.doc_name
                )
                if dify_doc_id:
                    doc.dify_dataset_id = dataset_id
                    doc.dify_document_id = dify_doc_id
                    doc.sync_status = "synced"
                    doc.sync_time = datetime.now()
                    synced_count += 1
                else:
                    doc.sync_status = "failed"
                    failed_count += 1
            except Exception as e:
                logger.error(f"同步文档 {doc.doc_name} 失败: {e}")
                doc.sync_status = "failed"
                failed_count += 1

        await db.commit()

        return {
            "total": len(docs),
            "synced": synced_count,
            "failed": failed_count
        }
