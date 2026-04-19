# -*- coding: utf-8 -*-
"""
上下文构建服务
从平台数据库和本地知识索引中获取结构化数据，组装为主流程可消费的上下文文本
"""

import logging
from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from backend_fastapi.models.pm_models import PMRequirement, PMSubRequirement, PMDefect
from backend_fastapi.models.test_mgt_models import TestCase
from backend_fastapi.models.ai_testcase_models import AIRagRetrievalLog
from backend_fastapi.services.AITestCase.attachment_service import AttachmentService
from backend_fastapi.services.AITestCase.rag.local_knowledge_index_service import LocalKnowledgeIndexService

logger = logging.getLogger(__name__)


class ContextBuilderService:
    """
    上下文构建服务
    从平台数据库中获取结构化数据，并补充知识库检索摘要
    """

    def __init__(self):
        """
        初始化上下文构建服务
        参数：
            无
        返回：
            None
        """
        self.attachment_service = AttachmentService()
        self.local_knowledge_index_service = LocalKnowledgeIndexService()

    async def build_knowledge_context(
        self,
        db: AsyncSession,
        doc_ids: list[int],
        query_text: str,
    ) -> dict:
        """
        构建知识库检索上下文
        参数：
            db (AsyncSession): 数据库会话
            doc_ids (list[int]): 已选知识文档ID
            query_text (str): 本轮检索查询
        返回：
            dict: 知识库检索结果
        """
        return await self.local_knowledge_index_service.retrieve_context(
            db=db,
            doc_ids=doc_ids,
            query_text=query_text,
        )

    async def build_requirement_context(
        self,
        db: AsyncSession,
        req_ids: List[int],
        sub_req_ids: Optional[List[int]] = None
    ) -> str:
        """
        构建需求上下文文本
        参数：
            db (AsyncSession): 数据库会话
            req_ids (list): 需求ID列表
            sub_req_ids (list): 子需求ID列表（可选）
        返回：
            str: 格式化的需求上下文文本
        """
        if not req_ids:
            return ""

        context_parts = ["## 关联需求信息\n"]

        result = await db.execute(
            select(PMRequirement).where(
                and_(
                    PMRequirement.req_id.in_(req_ids),
                    PMRequirement.del_flag == 0
                )
            )
        )
        requirements = result.scalars().all()

        for req in requirements:
            context_parts.append(f"### 需求：{req.req_code} - {req.title}")
            context_parts.append(f"- 优先级：{req.priority}")
            context_parts.append(f"- 状态：{req.status}")
            if req.description:
                context_parts.append(f"- 描述：{req.description}")
            context_parts.append("")

        if sub_req_ids:
            sub_result = await db.execute(
                select(PMSubRequirement).where(
                    and_(
                        PMSubRequirement.sub_req_id.in_(sub_req_ids),
                        PMSubRequirement.del_flag == 0
                    )
                )
            )
            sub_requirements = sub_result.scalars().all()
            if sub_requirements:
                context_parts.append("### 关联子需求\n")
                for sub in sub_requirements:
                    context_parts.append(f"- {sub.title}（优先级：{sub.priority}，状态：{sub.status}）")
                context_parts.append("")

        return "\n".join(context_parts)

    async def build_defect_context(
        self,
        db: AsyncSession,
        project_id: int,
        defect_ids: Optional[List[int]] = None
    ) -> str:
        """
        构建缺陷上下文文本
        参数：
            db (AsyncSession): 数据库会话
            project_id (int): 项目ID
            defect_ids (list): 指定缺陷ID列表（可选）
        返回：
            str: 格式化的缺陷上下文文本
        """
        context_parts = ["## 历史缺陷信息\n"]

        conditions = [PMDefect.project_id == project_id, PMDefect.del_flag == 0]
        if defect_ids:
            conditions.append(PMDefect.defect_id.in_(defect_ids))

        result = await db.execute(
            select(PMDefect).where(and_(*conditions)).limit(50)
        )
        defects = result.scalars().all()

        if not defects:
            return ""

        for defect in defects:
            context_parts.append(f"### 缺陷：{defect.defect_code} - {defect.title}")
            context_parts.append(f"- 严重度：{defect.severity}")
            context_parts.append(f"- 类型：{defect.defect_type}")
            context_parts.append(f"- 状态：{defect.status}")
            if defect.description:
                desc = defect.description[:500] if len(defect.description) > 500 else defect.description
                context_parts.append(f"- 描述：{desc}")
            context_parts.append("")

        return "\n".join(context_parts)

    async def build_testcase_context(
        self,
        db: AsyncSession,
        project_id: int,
        case_ids: Optional[List[int]] = None
    ) -> str:
        """
        构建历史测试用例上下文文本
        参数：
            db (AsyncSession): 数据库会话
            project_id (int): 项目ID
            case_ids (list): 指定用例ID列表（可选）
        返回：
            str: 格式化的历史用例上下文文本
        """
        context_parts = ["## 历史测试用例参考\n"]

        conditions = [TestCase.del_flag == 0]
        if case_ids:
            # 已明确选择的历史用例应直接进入上下文，不受项目归属限制。
            conditions.append(TestCase.case_id.in_(case_ids))
        else:
            conditions.append(TestCase.project_id == project_id)

        result = await db.execute(
            select(TestCase).where(and_(*conditions)).limit(30)
        )
        cases = result.scalars().all()

        if not cases:
            return ""

        type_map = {1: "功能测试", 2: "性能测试", 3: "安全性测试", 4: "回归测试", 5: "其他"}

        for case in cases:
            context_parts.append(f"### 用例：{case.case_code} - {case.case_name}")
            context_parts.append(f"- 类型：{type_map.get(case.case_type, '其他')}")
            context_parts.append(f"- 等级：{case.case_level}")
            if case.pre_condition:
                context_parts.append(f"- 前置条件：{case.pre_condition}")
            if case.steps:
                steps_text = case.steps[:500] if len(str(case.steps)) > 500 else case.steps
                context_parts.append(f"- 步骤：{steps_text}")
            if case.expected_result:
                context_parts.append(f"- 预期结果：{case.expected_result}")
            context_parts.append("")

        return "\n".join(context_parts)

    async def build_full_context(
        self,
        db: AsyncSession,
        context_config: dict,
        query_text: str = "",
    ) -> dict:
        """
        构建完整上下文（合并所有维度，包括附件内容）
        参数：
            db (AsyncSession): 数据库会话
            context_config (dict): 上下文配置，包含 project_id、req_ids、attachments 等
        返回：
            dict: 各维度上下文文本的字典
        """
        project_id = context_config.get("project_id")
        req_ids = context_config.get("req_ids", [])
        sub_req_ids = context_config.get("sub_req_ids", [])
        defect_ids = context_config.get("defect_ids", [])
        case_ids = context_config.get("case_ids", [])
        doc_ids = context_config.get("doc_ids", [])
        attachment_context = context_config.get("attachment_context", "") or ""
        attachments = context_config.get("attachments", []) or []
        user_preference_context = context_config.get("user_preference_context", "") or ""

        if not attachment_context and attachments:
            attachment_context = self.attachment_service.build_attachment_context(attachments)

        requirement_context = await self.build_requirement_context(db, req_ids, sub_req_ids)

        defect_context = ""
        testcase_context = ""
        if project_id:
            defect_context = await self.build_defect_context(db, project_id, defect_ids)
            testcase_context = await self.build_testcase_context(db, project_id, case_ids)

        knowledge_result = await self.build_knowledge_context(
            db=db,
            doc_ids=doc_ids,
            query_text=query_text,
        )
        knowledge_context = knowledge_result.get("knowledge_context", "")
        rag_retrieved_docs = knowledge_result.get("rag_retrieved_docs", [])

        # 写入 RAG 检索审计日志
        session_id = context_config.get("session_id")
        phase = context_config.get("phase", "context_preparing")
        if session_id and (rag_retrieved_docs or doc_ids):
            try:
                retrieval_log = AIRagRetrievalLog(
                    session_id=session_id,
                    phase=phase,
                    retrieval_source="local_index",
                    doc_refs_json=[
                        {"doc_ref": doc.get("doc_ref", ""), "score": doc.get("score", 0)}
                        for doc in rag_retrieved_docs
                    ] if rag_retrieved_docs else None,
                    filter_json={"doc_ids": doc_ids, "query_text": query_text[:200]} if doc_ids else None,
                    hit_count=len(rag_retrieved_docs),
                )
                db.add(retrieval_log)
                await db.flush()
            except Exception as exc:
                logger.warning("写入 RAG 检索审计日志失败: %s", exc)

        structured_context = "\n\n".join(filter(None, [
            requirement_context,
            defect_context,
            testcase_context,
            knowledge_context,
            user_preference_context,
            attachment_context
        ]))

        return {
            "requirement_context": requirement_context,
            "defect_context": defect_context,
            "testcase_context": testcase_context,
            "knowledge_context": knowledge_context,
            "attachment_context": attachment_context,
            "user_preference_context": user_preference_context,
            "rag_retrieved_docs": rag_retrieved_docs,
            "structured_context": structured_context
        }
