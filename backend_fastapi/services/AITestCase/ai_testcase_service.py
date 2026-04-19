# -*- coding: utf-8 -*-
"""
AI 测试用例生成 — 核心业务服务
管理生成会话、测试点提取与审核、用例生成与入库等完整业务流程
"""

import json
import logging
import uuid
from datetime import datetime
from typing import Any, AsyncGenerator, Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, func, desc, and_, or_
from sqlalchemy.exc import OperationalError, ProgrammingError
from sqlalchemy.orm import defer
from backend_fastapi.core.config import settings
from backend_fastapi.models.ai_testcase_models import (
    AIGenerationSession, AIGenerationTestPoint,
    AIAgentTask, AIAgentArtifact, AIAutomationResult,
    AIPersonalizationLog, AIGenerationQualityLog, AISessionMessage, AICustomModelConfig,
)
from backend_fastapi.models.test_mgt_models import TestCase
from backend_fastapi.services.AITestCase.context_snapshot_service import ContextSnapshotService
from backend_fastapi.services.AITestCase.dify_agent_service import DifyAgentService
from backend_fastapi.services.AITestCase.context_builder_service import ContextBuilderService
from backend_fastapi.services.AITestCase.langgraph.runtime_service import GraphRuntimeService

logger = logging.getLogger(__name__)


class AITestCaseService:
    """
    AI 测试用例生成核心服务
    管理生成会话、测试点审核、用例入库等完整业务流程
    """

    def __init__(self):
        """
        初始化服务，创建运行所需依赖对象
        参数：
            无
        返回：
            None
        """
        self.dify_service = DifyAgentService()
        self.context_builder = ContextBuilderService()
        self.graph_runtime = GraphRuntimeService()
        self.context_snapshot_service = ContextSnapshotService()

    def _use_langgraph_engine(self) -> bool:
        """
        判断当前是否启用 LangGraph 引擎
        参数：
            无
        返回：
            bool: 是否启用 LangGraph
        """
        return getattr(settings, "AI_ENGINE_TYPE", "dify").lower() == "langgraph"

    def _generate_thread_id(self) -> str:
        """
        生成 LangGraph 线程ID
        参数：
            无
        返回：
            str: 线程ID
        """
        return f"lg-{uuid.uuid4().hex}"

    def _generate_session_code(self) -> str:
        """
        生成唯一会话编号
        返回：
            str: 格式为 AIS-YYYYMMDD-XXXX 的会话编号
        """
        date_str = datetime.now().strftime("%Y%m%d")
        short_id = uuid.uuid4().hex[:6].upper()
        return f"AIS-{date_str}-{short_id}"

    def _normalize_context_config(self, context_config: Optional[dict]) -> dict:
        """
        归一化上下文配置，补齐缺省字段并保证附件主分析标记唯一
        参数：
            context_config (dict): 原始上下文配置
        返回：
            dict: 归一化后的上下文配置
        """
        normalized = dict(context_config or {})
        normalized.setdefault("project_id", None)
        normalized.setdefault("req_ids", [])
        normalized.setdefault("sub_req_ids", [])
        normalized.setdefault("defect_ids", [])
        normalized.setdefault("case_ids", [])
        normalized.setdefault("doc_ids", [])
        normalized.setdefault("knowledge_doc_ids", {})
        normalized.setdefault("attachment_context", "")

        attachments = []
        for item in normalized.get("attachments", []) or []:
            att = dict(item or {})
            att.setdefault("name", "")
            att.setdefault("text", "")
            att.setdefault("source_type", "file")
            att.setdefault("url", None)
            att.setdefault("is_primary", False)
            attachments.append(att)

        has_primary = any(att.get("is_primary") for att in attachments)
        if attachments and not has_primary:
            attachments[0]["is_primary"] = True
        if attachments and has_primary:
            primary_locked = False
            for att in attachments:
                if att.get("is_primary") and not primary_locked:
                    primary_locked = True
                elif att.get("is_primary"):
                    att["is_primary"] = False

        normalized["attachments"] = attachments
        return normalized

    def _build_session_summary(self, session: AIGenerationSession) -> dict:
        """
        构建会话摘要信息，避免列表接口返回过大的上下文正文
        参数：
            session (AIGenerationSession): 会话对象
        返回：
            dict: 会话摘要
        """
        return {
            "session_id": session.session_id,
            "session_code": session.session_code,
            "session_title": session.session_title,
            "project_id": session.project_id,
            "dify_conversation_id": session.dify_conversation_id,
            "langgraph_thread_id": session.langgraph_thread_id,
            "status": session.status,
            "current_phase": session.current_phase,
            "trigger_type": session.trigger_type,
            "model_name": session.model_name,
            "selected_model_id": session.selected_model_id,
            "total_tokens": session.total_tokens,
            "artifact_count": session.artifact_count,
            "create_by": session.create_by,
            "owner_user_id": session.owner_user_id,
            "create_time": session.create_time.strftime('%Y-%m-%d %H:%M:%S') if session.create_time else None,
            "update_time": session.update_time.strftime('%Y-%m-%d %H:%M:%S') if session.update_time else None,
            "del_flag": session.del_flag
        }

    def _build_session_access_condition(
        self,
        owner_user_id: Optional[int] = None,
        user_name: Optional[str] = None,
    ):
        """
        构建会话访问过滤条件，优先按 owner_user_id 校验，兼容旧数据按 create_by 回退
        参数：
            owner_user_id (int, optional): 归属用户ID
            user_name (str, optional): 当前登录用户名，用于兼容旧数据
        返回：
            Any: SQLAlchemy 过滤条件；若无需附加权限过滤则返回 None
        """
        normalized_user_name = str(user_name or "").strip()
        if owner_user_id is not None and normalized_user_name:
            return or_(
                AIGenerationSession.owner_user_id == owner_user_id,
                and_(
                    AIGenerationSession.owner_user_id.is_(None),
                    AIGenerationSession.create_by == normalized_user_name,
                ),
            )
        if owner_user_id is not None:
            return AIGenerationSession.owner_user_id == owner_user_id
        if normalized_user_name:
            return AIGenerationSession.create_by == normalized_user_name
        return None

    def _has_session_permission(
        self,
        session: AIGenerationSession,
        owner_user_id: Optional[int] = None,
        user_name: Optional[str] = None,
    ) -> bool:
        """
        校验当前用户是否有权访问指定会话
        参数：
            session (AIGenerationSession): 会话对象
            owner_user_id (int, optional): 当前用户ID
            user_name (str, optional): 当前用户名，用于兼容旧数据
        返回：
            bool: 是否具备访问权限
        """
        normalized_user_name = str(user_name or "").strip()
        if owner_user_id is None and not normalized_user_name:
            return True
        if session.owner_user_id is not None:
            return owner_user_id is not None and session.owner_user_id == owner_user_id
        return bool(normalized_user_name) and str(session.create_by or "").strip() == normalized_user_name

    async def _load_session_by_id(
        self,
        db: AsyncSession,
        session_id: int,
    ) -> Optional[AIGenerationSession]:
        """
        按主键加载未删除的会话记录
        参数：
            db (AsyncSession): 数据库会话
            session_id (int): 会话ID
        返回：
            AIGenerationSession | None: 会话对象，不存在时返回 None
        """
        result = await db.execute(
            select(AIGenerationSession).where(
                and_(
                    AIGenerationSession.session_id == session_id,
                    AIGenerationSession.del_flag == 0,
                )
            )
        )
        return result.scalar_one_or_none()

    def _build_effective_model_name(self, runtime_result: Optional[dict[str, Any]] = None) -> str:
        """
        获取本次运行实际生效的模型名称
        参数：
            runtime_result (dict | None): 运行时返回结果
        返回：
            str: 实际模型名称
        """
        runtime_result = runtime_result or {}
        model_name = str(runtime_result.get("model_name") or "").strip()
        if model_name:
            return model_name
        if self._use_langgraph_engine():
            return settings.LLM_MODEL_NAME or "heuristic-fallback"
        return "dify-chatflow"

    def _normalize_test_point_payload(self, test_points: Optional[List[dict[str, Any]]]) -> List[dict[str, Any]]:
        """
        归一化测试点载荷，避免空值和重复编号落库
        参数：
            test_points (list | None): 原始测试点列表
        返回：
            list: 归一化后的测试点列表
        """
        normalized_points: List[dict[str, Any]] = []
        seen_codes: set[str] = set()

        for index, item in enumerate(test_points or [], start=1):
            if not isinstance(item, dict):
                continue

            point_code = str(item.get("point_code") or item.get("id") or f"TP-{index:03d}").strip()[:32]
            name = str(item.get("name") or "").strip()[:256]
            if not point_code or not name or point_code in seen_codes:
                continue

            scenarios = item.get("scenarios") if isinstance(item.get("scenarios"), list) else []
            normalized_points.append({
                "point_code": point_code,
                "category": str(item.get("category") or "功能测试").strip()[:32] or "功能测试",
                "name": name,
                "description": str(item.get("description") or "").strip() or None,
                "source": str(item.get("source") or "AI生成").strip()[:256] or "AI生成",
                "priority": str(item.get("priority") or "P1").strip()[:8] or "P1",
                "scenarios": [str(scene).strip() for scene in scenarios if str(scene).strip()][:10],
                "is_manual": int(item.get("is_manual", 0) or 0),
            })
            seen_codes.add(point_code)

        return normalized_points

    async def _replace_session_test_points_records(
        self,
        db: AsyncSession,
        session_id: int,
        test_points: List[dict[str, Any]],
    ) -> None:
        """
        覆盖指定会话的测试点表记录
        参数：
            db (AsyncSession): 数据库会话
            session_id (int): 会话ID
            test_points (list): 最新测试点列表
        返回：
            None
        """
        await db.execute(
            update(AIGenerationTestPoint)
            .where(AIGenerationTestPoint.session_id == session_id)
            .values(is_confirmed=2)
        )

        for point_data in test_points:
            db.add(
                AIGenerationTestPoint(
                    session_id=session_id,
                    point_code=point_data.get("point_code", ""),
                    category=point_data.get("category", "功能测试"),
                    name=point_data.get("name", ""),
                    description=point_data.get("description"),
                    source=point_data.get("source", "AI生成"),
                    priority=point_data.get("priority", "P1"),
                    scenarios=point_data.get("scenarios", []),
                    is_confirmed=0,
                    is_manual=point_data.get("is_manual", 0),
                )
            )

    async def _save_snapshot_safely(
        self,
        db: AsyncSession,
        session: AIGenerationSession,
        phase: str,
        extracted_test_points: Optional[List[dict[str, Any]]] = None,
        generated_cases: Optional[List[dict[str, Any]]] = None,
    ) -> None:
        """
        安全保存上下文快照，避免快照失败影响主流程
        参数：
            db (AsyncSession): 数据库会话
            session (AIGenerationSession): 会话对象
            phase (str): 快照阶段
            extracted_test_points (list | None): 测试点列表
            generated_cases (list | None): 用例列表
        返回：
            None
        """
        try:
            await self.context_snapshot_service.save_session_snapshot(
                db=db,
                session=session,
                phase=phase,
                extracted_test_points=extracted_test_points,
                generated_cases=generated_cases,
            )
        except Exception as exc:
            await db.rollback()
            logger.error("保存上下文快照失败，session_id=%s: %s", session.session_id, exc)

    def _build_runtime_input_summary(self, user_message: str, context_config: Optional[dict[str, Any]] = None) -> str:
        """
        构建运行任务输入摘要
        参数：
            user_message (str): 用户输入
            context_config (dict | None): 上下文配置
        返回：
            str: 任务输入摘要
        """
        context_config = context_config or {}
        summary_parts = [f"用户输入：{str(user_message or '').strip()[:120]}"]
        project_id = context_config.get("project_id")
        if project_id is not None:
            summary_parts.append(f"项目ID：{project_id}")
        for field_name, label in (
            ("req_ids", "需求"),
            ("sub_req_ids", "子需求"),
            ("defect_ids", "缺陷"),
            ("case_ids", "历史用例"),
            ("doc_ids", "知识文档"),
        ):
            field_value = context_config.get(field_name) or []
            if field_value:
                summary_parts.append(f"{label}数量：{len(field_value)}")
        return "；".join(part for part in summary_parts if part)

    def _build_runtime_output_summary(
        self,
        phase: str,
        extracted_test_points: Optional[List[dict[str, Any]]] = None,
        generated_cases: Optional[List[dict[str, Any]]] = None,
        quality_review: Optional[dict[str, Any]] = None,
        warnings: Optional[List[str]] = None,
    ) -> str:
        """
        构建运行任务输出摘要
        参数：
            phase (str): 当前阶段
            extracted_test_points (list | None): 测试点列表
            generated_cases (list | None): 用例列表
            quality_review (dict | None): 质量评审结果
            warnings (list | None): 告警列表
        返回：
            str: 输出摘要
        """
        summary_parts = [f"阶段：{phase}"]
        if extracted_test_points:
            summary_parts.append(f"测试点数量：{len(extracted_test_points)}")
        if generated_cases:
            summary_parts.append(f"生成用例数量：{len(generated_cases)}")
        if quality_review:
            summary_parts.append(f"质量得分：{quality_review.get('score', 0)}")
        if warnings:
            summary_parts.append(f"告警数量：{len(warnings)}")
        return "；".join(part for part in summary_parts if part)

    def _build_personalization_summary(
        self,
        original_points: List[dict[str, Any]],
        modified_points: List[dict[str, Any]],
    ) -> str:
        """
        构建个性化学习摘要
        参数：
            original_points (list): 原始测试点列表
            modified_points (list): 用户确认后的测试点列表
        返回：
            str: 个性化学习摘要
        """
        original_codes = {str(point.get("point_code") or "").strip() for point in original_points if point.get("point_code")}
        modified_codes = {str(point.get("point_code") or "").strip() for point in modified_points if point.get("point_code")}
        added_count = len(modified_codes - original_codes)
        removed_count = len(original_codes - modified_codes)
        edited_count = max(0, len(modified_points) - added_count)
        return f"新增测试点 {added_count} 个；删除测试点 {removed_count} 个；保留或编辑测试点 {edited_count} 个"

    async def _create_runtime_task(
        self,
        db: AsyncSession,
        session_id: int,
        task_type: str,
        input_summary: str,
    ) -> AIAgentTask:
        """
        创建运行时任务记录
        参数：
            db (AsyncSession): 数据库会话
            session_id (int): 会话ID
            task_type (str): 任务类型
            input_summary (str): 输入摘要
        返回：
            AIAgentTask: 任务记录对象
        """
        runtime_task = AIAgentTask(
            session_id=session_id,
            parent_task_id=None,
            task_type=task_type,
            target_agent="langgraph_runtime",
            status="running",
            input_summary=input_summary[:1000],
            handoff_packet_json={"task_type": task_type, "source": "ai_testcase_service"},
            retry_count=0,
        )
        db.add(runtime_task)
        await db.flush()
        return runtime_task

    async def _complete_runtime_task(
        self,
        db: AsyncSession,
        runtime_task: Optional[AIAgentTask],
        output_summary: str,
        handoff_packet: Optional[dict[str, Any]] = None,
    ) -> None:
        """
        回写运行任务完成状态
        参数：
            db (AsyncSession): 数据库会话
            runtime_task (AIAgentTask | None): 任务记录对象
            output_summary (str): 输出摘要
            handoff_packet (dict | None): 交接包内容
        返回：
            None
        """
        if runtime_task is None:
            return
        runtime_task.status = "completed"
        runtime_task.output_summary = output_summary[:1000]
        runtime_task.error_message = None
        if handoff_packet is not None:
            runtime_task.handoff_packet_json = handoff_packet
        db.add(runtime_task)
        await db.flush()

    async def _mark_runtime_task_failed(
        self,
        db: AsyncSession,
        runtime_task: Optional[AIAgentTask],
        error_message: str,
    ) -> None:
        """
        回写运行任务失败状态
        参数：
            db (AsyncSession): 数据库会话
            runtime_task (AIAgentTask | None): 任务记录对象
            error_message (str): 错误信息
        返回：
            None
        """
        if runtime_task is None:
            return
        try:
            await db.rollback()
        except Exception:
            pass
        runtime_task.status = "failed"
        runtime_task.output_summary = "执行失败"
        runtime_task.error_message = str(error_message or "执行失败")[:1000]
        db.add(runtime_task)
        try:
            await db.commit()
        except Exception as exc:
            await db.rollback()
            logger.error("回写运行任务失败状态失败，task_id=%s: %s", runtime_task.task_id, exc)

    async def _attach_runtime_artifact(
        self,
        db: AsyncSession,
        session_id: int,
        task_id: Optional[int],
        artifact_type: str,
        artifact_path: str,
        artifact_title: str,
        artifact_summary: str,
    ) -> None:
        """
        记录运行产物索引
        参数：
            db (AsyncSession): 数据库会话
            session_id (int): 会话ID
            task_id (int | None): 任务ID
            artifact_type (str): 产物类型
            artifact_path (str): 产物路径
            artifact_title (str): 产物标题
            artifact_summary (str): 产物摘要
        返回：
            None
        """
        if task_id is None:
            return
        db.add(
            AIAgentArtifact(
                task_id=task_id,
                session_id=session_id,
                artifact_type=artifact_type[:32],
                artifact_path=artifact_path[:512],
                artifact_title=artifact_title[:128],
                artifact_summary=artifact_summary[:500],
            )
        )
        await db.flush()

    async def _count_session_artifacts(self, db: AsyncSession, session_id: int) -> int:
        """
        统计会话关联产物数量
        参数：
            db (AsyncSession): 数据库会话
            session_id (int): 会话ID
        返回：
            int: 产物数量
        """
        result = await db.execute(
            select(func.count()).select_from(AIAgentArtifact).where(AIAgentArtifact.session_id == session_id)
        )
        return int(result.scalar() or 0)

    async def _persist_quality_review_log(
        self,
        db: AsyncSession,
        session_id: int,
        quality_review: Optional[dict[str, Any]],
    ) -> None:
        """
        持久化质量评审日志
        参数：
            db (AsyncSession): 数据库会话
            session_id (int): 会话ID
            quality_review (dict | None): 质量评审结果
        返回：
            None
        """
        if not quality_review:
            return
        issues_payload = quality_review.get("issues", [])
        if isinstance(issues_payload, list):
            issues_payload = {"issues": issues_payload}
        elif not isinstance(issues_payload, dict):
            issues_payload = {"issues": [str(issues_payload)]}
        db.add(
            AIGenerationQualityLog(
                session_id=session_id,
                round_no=1,
                score=int(quality_review.get("score") or 0),
                issues_json=issues_payload,
                suggestion=str(quality_review.get("suggestion") or "").strip() or None,
            )
        )
        await db.flush()

    async def _persist_automation_results(
        self,
        db: AsyncSession,
        session_id: int,
        automation_results: Optional[List[dict[str, Any]]],
    ) -> None:
        """
        持久化自动化执行结果
        参数：
            db (AsyncSession): 数据库会话
            session_id (int): 会话ID
            automation_results (list | None): 自动化执行结果列表
        返回：
            None
        """
        for index, item in enumerate(automation_results or [], start=1):
            if not isinstance(item, dict):
                continue
            case_name = str(item.get("case_name") or item.get("name") or f"自动化执行结果{index}").strip()
            if not case_name:
                continue
            db.add(
                AIAutomationResult(
                    session_id=session_id,
                    case_id=item.get("case_id"),
                    case_name=case_name[:255],
                    execute_type=str(item.get("execute_type") or item.get("type") or "ui").strip()[:16] or "ui",
                    execute_status=str(item.get("execute_status") or item.get("status") or "passed").strip()[:16] or "passed",
                    result_summary=str(item.get("result_summary") or item.get("summary") or "").strip() or None,
                    evidence_json=item if isinstance(item, dict) else None,
                )
            )
        await db.flush()

    async def _persist_personalization_log(
        self,
        db: AsyncSession,
        user_id: str,
        session_id: int,
        original_points: List[dict[str, Any]],
        modified_points: List[dict[str, Any]],
    ) -> None:
        """
        持久化测试点确认过程中的个性化学习日志
        参数：
            db (AsyncSession): 数据库会话
            user_id (str): 用户ID
            session_id (int): 会话ID
            original_points (list): 原始测试点列表
            modified_points (list): 修改后的测试点列表
        返回：
            None
        """
        original_payload = {"test_points": original_points}
        modified_payload = {"test_points": modified_points}
        if json.dumps(original_payload, ensure_ascii=False, sort_keys=True) == json.dumps(modified_payload, ensure_ascii=False, sort_keys=True):
            return
        db.add(
            AIPersonalizationLog(
                user_id=str(user_id),
                session_id=session_id,
                action_type="confirm_test_points",
                original_data=original_payload,
                modified_data=modified_payload,
                preference_summary=self._build_personalization_summary(original_points, modified_points),
            )
        )
        await db.flush()

    async def _mark_session_failed(
        self,
        db: AsyncSession,
        session: AIGenerationSession,
        error_message: str,
    ) -> None:
        """
        回写会话失败状态
        参数：
            db (AsyncSession): 数据库会话
            session (AIGenerationSession): 会话对象
            error_message (str): 失败原因
        返回：
            None
        """
        try:
            await db.rollback()
        except Exception:
            pass

        session.status = "failed"
        session.current_phase = "failed"
        db.add(session)
        try:
            await db.commit()
        except Exception as exc:
            await db.rollback()
            logger.error(
                "回写失败状态失败，session_id=%s，原始原因=%s，提交错误=%s",
                session.session_id,
                error_message,
                exc,
            )

    async def create_session(
        self,
        db: AsyncSession,
        project_id: Optional[int],
        context_config: dict,
        user_id: str,
        user_name: str
    ) -> dict:
        """
        创建 AI 生成会话
        参数：
            db (AsyncSession): 数据库会话
            project_id (int, optional): 项目ID（可选）
            context_config (dict): 上下文关联配置
            user_id (str): 用户ID
            user_name (str): 用户昵称
        返回：
            dict: 包含 session_id、session_code
        """
        session_code = self._generate_session_code()
        thread_id = self._generate_thread_id()
        context_config = self._normalize_context_config(context_config)
        model_name = settings.LLM_MODEL_NAME if self._use_langgraph_engine() else "dify-chatflow"
        # 从上下文配置中提取用户选择的模型标识
        selected_model_id = context_config.get("selected_model_id") or None

        new_session = AIGenerationSession(
            session_code=session_code,
            project_id=project_id,
            status="init",
            current_phase="init",
            trigger_type="manual",
            context_config=context_config,
            create_by=user_name,
            owner_user_id=int(user_id) if user_id else None,
            model_name=model_name,
            selected_model_id=selected_model_id,
            langgraph_thread_id=thread_id,
        )
        db.add(new_session)
        await db.commit()
        await db.refresh(new_session)

        return {
            "session_id": new_session.session_id,
            "session_code": new_session.session_code,
            "session_title": new_session.session_title,
            "dify_conversation_id": new_session.dify_conversation_id,
            "langgraph_thread_id": new_session.langgraph_thread_id,
            "context_config": new_session.context_config,
            "project_id": new_session.project_id,
            "status": new_session.status,
            "current_phase": new_session.current_phase,
            "selected_model_id": new_session.selected_model_id,
            "owner_user_id": new_session.owner_user_id,
        }

    async def _extract_test_points_with_langgraph(
        self,
        db: AsyncSession,
        session: AIGenerationSession,
        user_message: str,
        user_id: str,
        attachment_context: str = "",
    ) -> AsyncGenerator[str, None]:
        """
        使用 LangGraph 引擎提取测试点
        参数：
            db (AsyncSession): 数据库会话
            session (AIGenerationSession): 当前会话
            user_message (str): 用户输入
            user_id (str): 用户ID
            attachment_context (str): 附件文本内容
        返回：
            AsyncGenerator: SSE 事件流
        """
        runtime_task: Optional[AIAgentTask] = None
        try:
            session.status = "extracting"
            session.current_phase = "context_preparing"
            session.confirmed_points_json = []
            session.generated_cases_json = None
            session.quality_review_json = None
            session.automation_results_json = None
            session.artifact_count = 0

            context_config = self._normalize_context_config(session.context_config)
            if attachment_context:
                context_config["attachment_context"] = attachment_context
            session.context_config = context_config
            await db.commit()

            # 注入审计所需的会话 ID 和阶段
            context_config["session_id"] = session.session_id
            context_config["phase"] = "extracting"
            full_context = await self.context_builder.build_full_context(
                db,
                context_config,
                query_text=user_message,
            )
            runtime_task = await self._create_runtime_task(
                db=db,
                session_id=session.session_id,
                task_type="extract_test_points",
                input_summary=self._build_runtime_input_summary(user_message=user_message, context_config=context_config),
            )
            await db.commit()
            yield f'data: {json.dumps({"event": "session_update", "data": {"session_id": session.session_id, "status": session.status, "current_phase": session.current_phase}}, ensure_ascii=False)}\n\n'

            thread_id = session.langgraph_thread_id or self._generate_thread_id()
            runtime_result = await self.graph_runtime.run_to_interrupt(
                session_id=session.session_id,
                thread_id=thread_id,
                project_id=session.project_id,
                user_id=user_id,
                user_message=user_message,
                context_config=context_config,
                context_payload=full_context,
            )

            extracted_test_points = self._normalize_test_point_payload(runtime_result.get("extracted_test_points", []))
            if not extracted_test_points:
                await self._mark_session_failed(db, session, "LangGraph 未生成可审核的测试点")
                yield f'data: {json.dumps({"event": "error", "message": "LangGraph 未生成可审核的测试点"}, ensure_ascii=False)}\n\n'
                return

            session.langgraph_thread_id = thread_id
            session.test_points_json = extracted_test_points
            session.context_budget_json = runtime_result.get("context_budget_json")
            session.compact_memory_json = runtime_result.get("compact_memory_json")
            session.model_name = self._build_effective_model_name(runtime_result)
            session.status = "reviewing"
            session.current_phase = runtime_result.get("current_phase", "reviewing") or "reviewing"
            await self._attach_runtime_artifact(
                db=db,
                session_id=session.session_id,
                task_id=runtime_task.task_id if runtime_task else None,
                artifact_type="test_points",
                artifact_path=f"session://{session.session_id}/test_points_json",
                artifact_title="测试点提取结果",
                artifact_summary=f"共提取 {len(extracted_test_points)} 个测试点",
            )
            session.artifact_count = await self._count_session_artifacts(db=db, session_id=session.session_id)
            await self._complete_runtime_task(
                db=db,
                runtime_task=runtime_task,
                output_summary=self._build_runtime_output_summary(
                    phase=session.current_phase,
                    extracted_test_points=extracted_test_points,
                    warnings=runtime_result.get("warnings", []),
                ),
                handoff_packet={
                    "metrics": runtime_result.get("metrics", {}),
                    "interrupt_payload": runtime_result.get("interrupt_payload"),
                    "current_phase": session.current_phase,
                },
            )

            await self._replace_session_test_points_records(
                db=db,
                session_id=session.session_id,
                test_points=extracted_test_points,
            )

            # 持久化用户消息和助手消息到 ai_session_message
            try:
                model_name = session.model_name or getattr(settings, "LLM_MODEL_NAME", "")
                await self.save_session_message(
                    db=db, session_id=session.session_id, role="user",
                    content=user_message, message_type="extract",
                    input_tokens=0, output_tokens=0,
                    model_name=model_name,
                    owner_user_id=session.owner_user_id,
                    create_by=session.create_by,
                )
                assistant_summary = f"已提取 {len(extracted_test_points)} 个测试点"
                await self.save_session_message(
                    db=db, session_id=session.session_id, role="assistant",
                    content=assistant_summary, message_type="extract",
                    input_tokens=0, output_tokens=0,
                    model_name=model_name,
                    owner_user_id=session.owner_user_id,
                    create_by=session.create_by,
                )
            except Exception as msg_exc:
                logger.warning("持久化提取阶段消息失败，session_id=%s: %s", session.session_id, msg_exc)

            # 自动生成标题（首条消息时触发）
            if not session.session_title:
                try:
                    auto_title = await self._generate_session_title(db, session, user_message)
                    if auto_title:
                        session.session_title = auto_title
                except Exception as title_exc:
                    logger.warning("自动生成会话标题失败，session_id=%s: %s", session.session_id, title_exc)

            await db.commit()

            await self._save_snapshot_safely(
                db=db,
                session=session,
                phase="reviewing",
                extracted_test_points=extracted_test_points,
            )

            yield f'data: {json.dumps({"event": "session_update", "data": {"session_id": session.session_id, "status": session.status, "current_phase": session.current_phase, "langgraph_thread_id": thread_id}}, ensure_ascii=False)}\n\n'
            yield f'data: {json.dumps({"event": "test_points", "data": extracted_test_points, "thread_id": thread_id, "interrupt_payload": runtime_result.get("interrupt_payload"), "metrics": runtime_result.get("metrics", {})}, ensure_ascii=False)}\n\n'
        except Exception as exc:
            await self._mark_runtime_task_failed(db=db, runtime_task=runtime_task, error_message=str(exc))
            logger.exception("LangGraph 提取测试点失败，session_id=%s", session.session_id)
            await self._mark_session_failed(db, session, str(exc))
            yield f'data: {json.dumps({"event": "error", "message": "提取测试点失败，请稍后重试"}, ensure_ascii=False)}\n\n'

    async def _generate_cases_with_langgraph(
        self,
        db: AsyncSession,
        session: AIGenerationSession,
    ) -> AsyncGenerator[str, None]:
        """
        使用 LangGraph 引擎从审核中断点恢复并生成用例
        参数：
            db (AsyncSession): 数据库会话
            session (AIGenerationSession): 当前会话
        返回：
            AsyncGenerator: SSE 事件流
        """
        confirmed_points = session.confirmed_points_json or []
        if not confirmed_points:
            yield f'data: {json.dumps({"event": "error", "message": "没有已确认的测试点"}, ensure_ascii=False)}\n\n'
            return

        runtime_task: Optional[AIAgentTask] = None
        try:
            context_config = self._normalize_context_config(session.context_config)
            # 注入审计所需的会话 ID 和阶段
            context_config["session_id"] = session.session_id
            context_config["phase"] = "generating"
            full_context = await self.context_builder.build_full_context(
                db,
                context_config,
                query_text="；".join(
                    str(point.get("name", "")).strip()
                    for point in confirmed_points
                    if str(point.get("name", "")).strip()
                ),
            )

            session.status = "generating"
            session.current_phase = "generating"
            await db.commit()
            runtime_task = await self._create_runtime_task(
                db=db,
                session_id=session.session_id,
                task_type="generate_cases",
                input_summary=self._build_runtime_input_summary(
                    user_message="；".join(
                        str(point.get("name", "")).strip()
                        for point in confirmed_points
                        if str(point.get("name", "")).strip()
                    ),
                    context_config=context_config,
                ),
            )
            await db.commit()

            yield f'data: {json.dumps({"event": "session_update", "data": {"session_id": session.session_id, "status": session.status, "current_phase": session.current_phase, "langgraph_thread_id": session.langgraph_thread_id}}, ensure_ascii=False)}\n\n'

            thread_id = session.langgraph_thread_id or self._generate_thread_id()
            runtime_result = await self.graph_runtime.resume_from_interrupt(
                thread_id=thread_id,
                confirmed_points=confirmed_points,
                context_payload=full_context,
            )

            generated_cases = [case for case in runtime_result.get("generated_cases", []) if isinstance(case, dict)]
            if not generated_cases:
                await self._mark_session_failed(db, session, "LangGraph 未生成任何测试用例")
                yield f'data: {json.dumps({"event": "error", "message": "LangGraph 未生成任何测试用例"}, ensure_ascii=False)}\n\n'
                return

            session.langgraph_thread_id = thread_id
            session.generated_cases_json = generated_cases
            session.quality_review_json = runtime_result.get("quality_review") or {}
            session.automation_results_json = runtime_result.get("automation_results") or []
            session.context_budget_json = runtime_result.get("context_budget_json")
            session.compact_memory_json = runtime_result.get("compact_memory_json")
            session.model_name = self._build_effective_model_name(runtime_result)
            session.status = "completed"
            session.current_phase = runtime_result.get("current_phase", "completed") or "completed"
            await self._persist_quality_review_log(
                db=db,
                session_id=session.session_id,
                quality_review=runtime_result.get("quality_review") or {},
            )
            await self._persist_automation_results(
                db=db,
                session_id=session.session_id,
                automation_results=runtime_result.get("automation_results") or [],
            )
            await self._attach_runtime_artifact(
                db=db,
                session_id=session.session_id,
                task_id=runtime_task.task_id if runtime_task else None,
                artifact_type="generated_cases",
                artifact_path=f"session://{session.session_id}/generated_cases_json",
                artifact_title="测试用例生成结果",
                artifact_summary=f"共生成 {len(generated_cases)} 条测试用例",
            )
            await self._attach_runtime_artifact(
                db=db,
                session_id=session.session_id,
                task_id=runtime_task.task_id if runtime_task else None,
                artifact_type="quality_review",
                artifact_path=f"session://{session.session_id}/quality_review_json",
                artifact_title="质量评审结果",
                artifact_summary=f"质量得分 {int((runtime_result.get('quality_review') or {}).get('score') or 0)}",
            )
            if runtime_result.get("automation_results"):
                await self._attach_runtime_artifact(
                    db=db,
                    session_id=session.session_id,
                    task_id=runtime_task.task_id if runtime_task else None,
                    artifact_type="automation_results",
                    artifact_path=f"session://{session.session_id}/automation_results_json",
                    artifact_title="自动化执行结果",
                    artifact_summary=f"共记录 {len(runtime_result.get('automation_results') or [])} 条自动化结果",
                )
            session.artifact_count = await self._count_session_artifacts(db=db, session_id=session.session_id)
            await self._complete_runtime_task(
                db=db,
                runtime_task=runtime_task,
                output_summary=self._build_runtime_output_summary(
                    phase=session.current_phase,
                    generated_cases=generated_cases,
                    quality_review=runtime_result.get("quality_review") or {},
                    warnings=runtime_result.get("warnings", []),
                ),
                handoff_packet={
                    "metrics": runtime_result.get("metrics", {}),
                    "quality_review": runtime_result.get("quality_review") or {},
                    "warnings": runtime_result.get("warnings", []),
                    "current_phase": session.current_phase,
                },
            )
            await db.commit()

            # 持久化生成阶段消息到 ai_session_message
            try:
                model_name = session.model_name or getattr(settings, "LLM_MODEL_NAME", "")
                points_summary = "；".join(
                    str(p.get("name", "")).strip() for p in confirmed_points[:5] if str(p.get("name", "")).strip()
                )
                await self.save_session_message(
                    db=db, session_id=session.session_id, role="user",
                    content=f"确认测试点并生成用例：{points_summary}", message_type="generate",
                    input_tokens=0, output_tokens=0,
                    model_name=model_name,
                    owner_user_id=session.owner_user_id,
                    create_by=session.create_by,
                )
                case_summary = f"已生成 {len(generated_cases)} 条测试用例"
                await self.save_session_message(
                    db=db, session_id=session.session_id, role="assistant",
                    content=case_summary, message_type="generate",
                    input_tokens=0, output_tokens=0,
                    model_name=model_name,
                    owner_user_id=session.owner_user_id,
                    create_by=session.create_by,
                )
                await db.commit()
            except Exception as msg_exc:
                logger.warning("持久化生成阶段消息失败，session_id=%s: %s", session.session_id, msg_exc)

            await self._save_snapshot_safely(
                db=db,
                session=session,
                phase="completed",
                generated_cases=generated_cases,
            )

            yield f'data: {json.dumps({"event": "session_update", "data": {"session_id": session.session_id, "status": session.status, "current_phase": session.current_phase, "langgraph_thread_id": thread_id, "quality_review": runtime_result.get("quality_review")}}, ensure_ascii=False)}\n\n'
            yield f'data: {json.dumps({"event": "generated_cases", "data": generated_cases, "quality_review": runtime_result.get("quality_review"), "warnings": runtime_result.get("warnings", []), "metrics": runtime_result.get("metrics", {})}, ensure_ascii=False)}\n\n'
        except Exception as exc:
            await self._mark_runtime_task_failed(db=db, runtime_task=runtime_task, error_message=str(exc))
            logger.exception("LangGraph 生成测试用例失败，session_id=%s", session.session_id)
            await self._mark_session_failed(db, session, str(exc))
            yield f'data: {json.dumps({"event": "error", "message": "生成测试用例失败，请稍后重试"}, ensure_ascii=False)}\n\n'

    async def _chat_with_langgraph(
        self,
        db: AsyncSession,
        session: AIGenerationSession,
        message: str,
        attachment_context: str = "",
    ) -> AsyncGenerator[str, None]:
        """
        使用 LangGraph 运行时的启发式问答能力回复消息
        参数：
            db (AsyncSession): 数据库会话
            session (AIGenerationSession): 当前会话
            message (str): 用户消息
            attachment_context (str): 附件文本内容
        返回：
            AsyncGenerator: SSE 事件流
        """
        context_config = self._normalize_context_config(session.context_config)
        if attachment_context:
            context_config["attachment_context"] = attachment_context
            session.context_config = context_config
            await db.commit()

        full_context = await self.context_builder.build_full_context(
            db,
            context_config,
            query_text=message,
        )
        response_text = self.graph_runtime.build_chat_response(message, full_context)
        if not session.langgraph_thread_id:
            session.langgraph_thread_id = self._generate_thread_id()
            await db.commit()

        # 估算本次对话 token 消耗（粗略按字符数 / 2 估算）
        input_tokens = max(len(message) // 2, 1)
        output_tokens = max(len(response_text) // 2, 1)
        total_msg_tokens = input_tokens + output_tokens
        estimated_cost = round(total_msg_tokens * 0.000002, 6)

        # 累加到会话级别统计
        session.total_tokens = (session.total_tokens or 0) + total_msg_tokens

        # 持久化用户消息和助手消息到 ai_session_message
        model_name = session.model_name or getattr(settings, "LLM_MODEL_NAME", "")
        try:
            await self.save_session_message(
                db=db, session_id=session.session_id, role="user",
                content=message, message_type="chat",
                input_tokens=input_tokens, output_tokens=0,
                model_name=model_name,
                owner_user_id=session.owner_user_id,
                create_by=session.create_by,
            )
            await self.save_session_message(
                db=db, session_id=session.session_id, role="assistant",
                content=response_text, message_type="chat",
                input_tokens=0, output_tokens=output_tokens,
                model_name=model_name,
                owner_user_id=session.owner_user_id,
                create_by=session.create_by,
            )
        except Exception as exc:
            logger.warning("持久化对话消息失败，session_id=%s: %s", session.session_id, exc)

        # 自动生成标题（首条消息时触发）
        if not session.session_title:
            try:
                auto_title = await self._generate_session_title(db, session, message)
                if auto_title:
                    session.session_title = auto_title
            except Exception as exc:
                logger.warning("自动生成会话标题失败，session_id=%s: %s", session.session_id, exc)

        await db.commit()

        yield f'data: {json.dumps({"event": "message", "content": response_text, "thread_id": session.langgraph_thread_id}, ensure_ascii=False)}\n\n'
        yield f'data: {json.dumps({"event": "message_end", "thread_id": session.langgraph_thread_id, "total_tokens": total_msg_tokens, "input_tokens": input_tokens, "output_tokens": output_tokens, "estimated_cost": estimated_cost}, ensure_ascii=False)}\n\n'

    async def get_session_list(
        self,
        db: AsyncSession,
        project_id: int = None,
        user_name: str = None,
        owner_user_id: Optional[int] = None,
        page: int = 1,
        page_size: int = 20
    ) -> dict:
        """
        获取会话列表（分页），支持按用户筛选
        参数：
            db (AsyncSession): 数据库会话
            project_id (int): 项目ID，为空时查全部
            user_name (str): 创建人姓名，用于兼容旧数据筛选
            owner_user_id (int, optional): 归属用户ID，优先用于权限隔离
            page (int): 页码
            page_size (int): 每页数量
        返回：
            dict: 包含 items（会话列表）和 total（总数）
        """
        conditions = [
            AIGenerationSession.del_flag == 0
        ]
        if project_id is not None:
            conditions.append(AIGenerationSession.project_id == project_id)
        access_condition = self._build_session_access_condition(
            owner_user_id=owner_user_id,
            user_name=user_name,
        )
        if access_condition is not None:
            conditions.append(access_condition)

        # 查询总数
        count_result = await db.execute(
            select(func.count()).select_from(AIGenerationSession).where(and_(*conditions))
        )
        total = count_result.scalar()

        # 查询分页数据
        offset = (page - 1) * page_size
        result = await db.execute(
            select(AIGenerationSession)
            .options(
                defer(AIGenerationSession.test_points_json),
                defer(AIGenerationSession.confirmed_points_json),
                defer(AIGenerationSession.generated_cases_json),
                defer(AIGenerationSession.quality_review_json),
                defer(AIGenerationSession.automation_results_json),
                defer(AIGenerationSession.context_budget_json),
                defer(AIGenerationSession.compact_memory_json),
                defer(AIGenerationSession.context_config)
            )
            .where(and_(*conditions))
            .order_by(desc(AIGenerationSession.create_time))
            .offset(offset)
            .limit(page_size)
        )
        sessions = result.scalars().all()

        return {
            "items": [self._build_session_summary(s) for s in sessions],
            "total": total,
            "page": page,
            "page_size": page_size
        }

    async def get_session_detail(
        self,
        db: AsyncSession,
        session_id: int,
        owner_user_id: Optional[int] = None,
        user_name: Optional[str] = None,
    ) -> Optional[dict]:
        """
        获取会话详情
        参数：
            db (AsyncSession): 数据库会话
            session_id (int): 会话ID
            owner_user_id (int, optional): 归属用户ID，传入时校验权限
        返回：
            dict: 会话详情，不存在返回 None
        """
        session = await self._load_session_by_id(db=db, session_id=session_id)
        if not session:
            return None
        if not self._has_session_permission(session, owner_user_id=owner_user_id, user_name=user_name):
            return None
        data = session.to_dict()
        data["context_config"] = self._normalize_context_config(data.get("context_config"))
        # 标记是否有消息记录（供前端判断是否需要额外加载消息）
        msg_count_result = await db.execute(
            select(func.count()).select_from(AISessionMessage).where(
                and_(AISessionMessage.session_id == session_id, AISessionMessage.del_flag == 0)
            )
        )
        data["has_messages"] = (msg_count_result.scalar() or 0) > 0
        return data

    async def update_session_context(
        self,
        db: AsyncSession,
        session_id: int,
        context_config: dict,
        owner_user_id: Optional[int] = None,
        user_name: Optional[str] = None,
    ) -> dict:
        """
        更新指定会话的上下文配置
        参数：
            db (AsyncSession): 数据库会话
            session_id (int): 会话ID
            context_config (dict): 最新上下文配置
        返回：
            dict: 更新后的会话详情
        """
        session = await self._load_session_by_id(db=db, session_id=session_id)
        if not session:
            raise ValueError("会话不存在")
        if not self._has_session_permission(session, owner_user_id=owner_user_id, user_name=user_name):
            raise PermissionError("无权操作此会话")

        normalized_context = self._normalize_context_config(context_config)
        session.context_config = normalized_context
        session.project_id = normalized_context.get("project_id")
        # 同步持久化 selected_model_id 到会话主字段，允许显式清空
        session.selected_model_id = normalized_context.get("selected_model_id") or None
        await db.commit()
        await db.refresh(session)

        data = session.to_dict()
        data["context_config"] = normalized_context
        return data

    async def extract_test_points(
        self,
        db: AsyncSession,
        session_id: int,
        user_message: str,
        user_id: str,
        attachment_context: str = "",
        owner_user_id: Optional[int] = None,
        user_name: Optional[str] = None,
    ) -> AsyncGenerator[str, None]:
        """
        阶段1：提取测试点（SSE 流式）
        默认使用 LangGraph 引擎，旧 Dify 链路仅在 AI_ENGINE_TYPE=dify 时触发
        参数：
            db (AsyncSession): 数据库会话
            session_id (int): 会话ID
            user_message (str): 用户描述
            user_id (str): 用户ID
            attachment_context (str): 用户上传文件/链接解析后的文本内容
        返回：
            AsyncGenerator: SSE 事件流
        """
        # 获取会话信息
        session = await self._load_session_by_id(db=db, session_id=session_id)
        if not session:
            yield f'data: {json.dumps({"event": "error", "message": "会话不存在"}, ensure_ascii=False)}\n\n'
            return
        if not self._has_session_permission(session, owner_user_id=owner_user_id, user_name=user_name):
            yield f'data: {json.dumps({"event": "error", "message": "无权访问此会话"}, ensure_ascii=False)}\n\n'
            return

        if self._use_langgraph_engine():
            async for event in self._extract_test_points_with_langgraph(
                db=db,
                session=session,
                user_message=user_message,
                user_id=user_id,
                attachment_context=attachment_context,
            ):
                yield event
            return

        # 更新会话状态为提取中
        session.status = "extracting"
        session.current_phase = "extracting"
        await db.commit()

        # 构建上下文（注入附件内容并持久化到会话）
        context_config = self._normalize_context_config(session.context_config)
        if attachment_context:
            context_config["attachment_context"] = attachment_context
            session.context_config = context_config
        full_context = await self.context_builder.build_full_context(
            db,
            context_config,
            query_text=user_message,
        )

        # 拼接发送给 Dify 的输入
        inputs = {
            "phase": "extract_points",
            "structured_context": full_context.get("structured_context", ""),
            "project_id": str(context_config.get("project_id", ""))
        }

        # 调用 Dify 流式接口
        collected_content = ""
        conversation_id = session.dify_conversation_id
        total_tokens = 0

        async for sse_event in self.dify_service.send_message_stream(
            message=user_message,
            user_id=user_id,
            conversation_id=conversation_id,
            inputs=inputs
        ):
            yield sse_event

            # 解析 SSE 事件，收集完整内容用于持久化
            if sse_event.startswith("data: ") and sse_event.strip() != "data: [DONE]":
                try:
                    data = json.loads(sse_event[6:])
                    if data.get("event") == "message":
                        collected_content += data.get("content", "")
                        # 更新 conversation_id
                        if data.get("conversation_id") and not conversation_id:
                            conversation_id = data["conversation_id"]
                    elif data.get("event") == "message_end":
                        total_tokens = data.get("total_tokens", 0)
                        if data.get("conversation_id"):
                            conversation_id = data["conversation_id"]
                except json.JSONDecodeError:
                    pass

        # 流式结束后，尝试从回复内容中解析测试点
        test_points = self._parse_test_points_from_content(collected_content)

        # 持久化到数据库
        session.context_config = self._normalize_context_config(session.context_config)
        session.dify_conversation_id = conversation_id
        session.test_points_json = test_points
        session.total_tokens = (session.total_tokens or 0) + total_tokens
        session.status = "reviewing"
        session.current_phase = "reviewing"
        await db.commit()

        # 如果解析到了测试点，保存到测试点表
        if test_points:
            for tp in test_points:
                point = AIGenerationTestPoint(
                    session_id=session_id,
                    point_code=tp.get("id", tp.get("point_code", "")),
                    category=tp.get("category", "功能测试"),
                    name=tp.get("name", ""),
                    description=tp.get("description", ""),
                    source=tp.get("source", ""),
                    priority=tp.get("priority", "P1"),
                    scenarios=tp.get("scenarios", []),
                    is_confirmed=0,
                    is_manual=0
                )
                db.add(point)
            await db.commit()

            # 发送测试点提取完成事件
            yield f'data: {json.dumps({"event": "test_points", "data": test_points}, ensure_ascii=False)}\n\n'

    def _parse_test_points_from_content(self, content: str) -> list:
        """
        从 AI 回复内容中解析测试点 JSON
        参数：
            content (str): AI 回复的完整文本
        返回：
            list: 测试点列表
        """
        try:
            # 尝试找到 JSON 代码块
            json_start = content.find("```json")
            if json_start != -1:
                json_start = content.find("\n", json_start) + 1
                json_end = content.find("```", json_start)
                if json_end != -1:
                    json_str = content[json_start:json_end].strip()
                    data = json.loads(json_str)
                    return data.get("test_points", data if isinstance(data, list) else [])

            # 尝试直接解析整个内容
            json_start = content.find("{")
            json_end = content.rfind("}") + 1
            if json_start != -1 and json_end > json_start:
                json_str = content[json_start:json_end]
                data = json.loads(json_str)
                return data.get("test_points", [])
        except (json.JSONDecodeError, AttributeError) as e:
            logger.warning(f"解析测试点 JSON 失败: {e}")
        return []

    async def get_test_points(
        self,
        db: AsyncSession,
        session_id: int,
        owner_user_id: Optional[int] = None,
        user_name: Optional[str] = None,
    ) -> list:
        """
        获取指定会话的测试点列表
        参数：
            db (AsyncSession): 数据库会话
            session_id (int): 会话ID
        返回：
            list: 测试点列表
        """
        session = await self._load_session_by_id(db=db, session_id=session_id)
        if not session:
            raise LookupError("会话不存在")
        if not self._has_session_permission(session, owner_user_id=owner_user_id, user_name=user_name):
            raise PermissionError("无权访问此会话")

        result = await db.execute(
            select(AIGenerationTestPoint)
            .where(
                and_(
                    AIGenerationTestPoint.session_id == session_id,
                    AIGenerationTestPoint.is_confirmed != 2,
                )
            )
            .order_by(AIGenerationTestPoint.point_code)
        )
        points = result.scalars().all()
        return [p.to_dict() for p in points]

    async def confirm_test_points(
        self,
        db: AsyncSession,
        session_id: int,
        confirmed_points: List[dict],
        user_id: str,
        owner_user_id: Optional[int] = None,
        user_name: Optional[str] = None,
    ) -> dict:
        """
        确认测试点（用户审核后提交确认的测试点列表）
        参数：
            db (AsyncSession): 数据库会话
            session_id (int): 会话ID
            confirmed_points (list): 确认后的测试点列表
        返回：
            dict: 确认结果（确认数量等）
        """
        normalized_points = self._normalize_test_point_payload(confirmed_points)
        if not normalized_points:
            raise ValueError("confirmed_points 不能为空")

        session = await self._load_session_by_id(db=db, session_id=session_id)
        if not session:
            raise LookupError("会话不存在")
        if not self._has_session_permission(session, owner_user_id=owner_user_id, user_name=user_name):
            raise PermissionError("无权操作此会话")
        if session.status not in {"reviewing", "confirmed"}:
            raise ValueError("当前会话状态不允许确认测试点")

        existing_points_result = await db.execute(
            select(AIGenerationTestPoint).where(
                and_(
                    AIGenerationTestPoint.session_id == session_id,
                    AIGenerationTestPoint.is_confirmed != 2,
                )
            )
        )
        existing_points_list = existing_points_result.scalars().all()
        existing_points = {
            point.point_code: point
            for point in existing_points_list
        }
        original_points = [point.to_dict() for point in existing_points_list]

        # 先将该会话下所有测试点标记为删除
        await db.execute(
            update(AIGenerationTestPoint)
            .where(AIGenerationTestPoint.session_id == session_id)
            .values(is_confirmed=2)
        )

        # 根据确认列表更新或新增测试点
        confirmed_count = 0
        for point_data in normalized_points:
            existing_point = existing_points.get(point_data.get("point_code", ""))

            if existing_point:
                # 更新已有测试点为已确认
                existing_point.is_confirmed = 1
                existing_point.name = point_data.get("name", existing_point.name)
                existing_point.description = point_data.get("description", existing_point.description)
                existing_point.category = point_data.get("category", existing_point.category)
                existing_point.source = point_data.get("source", existing_point.source)
                existing_point.priority = point_data.get("priority", existing_point.priority)
                existing_point.scenarios = point_data.get("scenarios", existing_point.scenarios)
            else:
                # 新增手动添加的测试点
                new_point = AIGenerationTestPoint(
                    session_id=session_id,
                    point_code=point_data.get("point_code", f"TP-M{confirmed_count+1:03d}"),
                    category=point_data.get("category", "功能测试"),
                    name=point_data.get("name", ""),
                    description=point_data.get("description", ""),
                    source=point_data.get("source", "手动添加"),
                    priority=point_data.get("priority", "P1"),
                    scenarios=point_data.get("scenarios", []),
                    is_confirmed=1,
                    is_manual=1
                )
                db.add(new_point)

            confirmed_count += 1

        # 更新会话状态和确认的测试点 JSON
        session.confirmed_points_json = normalized_points
        session.status = "confirmed"
        session.current_phase = "confirmed"
        await self._persist_personalization_log(
            db=db,
            user_id=user_id,
            session_id=session_id,
            original_points=original_points,
            modified_points=normalized_points,
        )

        await db.commit()

        return {
            "confirmed_count": confirmed_count,
            "session_id": session_id,
            "session_status": session.status,
        }

    async def generate_cases(
        self,
        db: AsyncSession,
        session_id: int,
        user_id: str,
        owner_user_id: Optional[int] = None,
        user_name: Optional[str] = None,
    ) -> AsyncGenerator[str, None]:
        """
        阶段2：基于确认的测试点生成完整用例（SSE 流式）
        参数：
            db (AsyncSession): 数据库会话
            session_id (int): 会话ID
            user_id (str): 用户ID
        返回：
            AsyncGenerator: SSE 事件流
        """
        # 获取会话信息
        session = await self._load_session_by_id(db=db, session_id=session_id)
        if not session:
            yield f'data: {json.dumps({"event": "error", "message": "会话不存在"}, ensure_ascii=False)}\n\n'
            return
        if not self._has_session_permission(session, owner_user_id=owner_user_id, user_name=user_name):
            yield f'data: {json.dumps({"event": "error", "message": "无权访问此会话"}, ensure_ascii=False)}\n\n'
            return

        if self._use_langgraph_engine():
            async for event in self._generate_cases_with_langgraph(
                db=db,
                session=session,
            ):
                yield event
            return

        # 获取已确认的测试点
        confirmed_points = session.confirmed_points_json
        if not confirmed_points:
            yield f'data: {json.dumps({"event": "error", "message": "没有已确认的测试点"}, ensure_ascii=False)}\n\n'
            return

        # 更新会话状态
        session.status = "generating"
        session.current_phase = "generating"
        await db.commit()

        message = f"请根据以下已确认的 {len(confirmed_points)} 个测试点，生成完整的测试用例。"

        # 构建上下文（使用会话中已持久化的附件和左侧参考配置）
        context_config = self._normalize_context_config(session.context_config)
        full_context = await self.context_builder.build_full_context(
            db,
            context_config,
            query_text=message,
        )

        # 拼接发送给 Dify 的输入
        inputs = {
            "phase": "generate_cases",
            "structured_context": full_context.get("structured_context", ""),
            "confirmed_test_points": json.dumps(confirmed_points, ensure_ascii=False),
            "project_id": str(context_config.get("project_id", ""))
        }

        # 调用 Dify 流式接口
        collected_content = ""
        total_tokens = 0

        async for sse_event in self.dify_service.send_message_stream(
            message=message,
            user_id=user_id,
            conversation_id=session.dify_conversation_id,
            inputs=inputs
        ):
            yield sse_event

            # 收集内容
            if sse_event.startswith("data: ") and sse_event.strip() != "data: [DONE]":
                try:
                    data = json.loads(sse_event[6:])
                    if data.get("event") == "message":
                        collected_content += data.get("content", "")
                    elif data.get("event") == "message_end":
                        total_tokens = data.get("total_tokens", 0)
                except json.JSONDecodeError:
                    pass

        # 解析生成的用例
        generated_cases = self._parse_cases_from_content(collected_content)

        # 持久化
        session.generated_cases_json = generated_cases
        session.total_tokens = (session.total_tokens or 0) + total_tokens
        session.status = "completed"
        session.current_phase = "completed"
        await db.commit()

        # 发送用例生成完成事件
        if generated_cases:
            yield f'data: {json.dumps({"event": "generated_cases", "data": generated_cases}, ensure_ascii=False)}\n\n'

    def _parse_cases_from_content(self, content: str) -> list:
        """
        从 AI 回复内容中解析用例 JSON
        参数：
            content (str): AI 回复的完整文本
        返回：
            list: 用例列表
        """
        try:
            # 尝试找到 JSON 代码块
            json_start = content.find("```json")
            if json_start != -1:
                json_start = content.find("\n", json_start) + 1
                json_end = content.find("```", json_start)
                if json_end != -1:
                    json_str = content[json_start:json_end].strip()
                    data = json.loads(json_str)
                    return data.get("test_cases", data if isinstance(data, list) else [])

            # 尝试直接解析
            json_start = content.find("{")
            json_end = content.rfind("}") + 1
            if json_start != -1 and json_end > json_start:
                json_str = content[json_start:json_end]
                data = json.loads(json_str)
                return data.get("test_cases", [])
        except (json.JSONDecodeError, AttributeError) as e:
            logger.warning(f"解析用例 JSON 失败: {e}")
        return []

    async def save_cases_to_db(
        self,
        db: AsyncSession,
        session_id: int,
        cases: List[dict],
        module_id: Optional[int],
        plan_id: Optional[int],
        req_id: Optional[int],
        sub_req_id: Optional[int],
        user_name: str,
        owner_user_id: Optional[int] = None,
    ) -> dict:
        """
        将生成的用例保存入库到 test_case 表
        参数：
            db (AsyncSession): 数据库会话
            session_id (int): 会话ID
            cases (list): 要保存的用例列表
            module_id (int): 目标模块ID
            plan_id (int): 关联测试计划ID
            req_id (int): 关联需求ID
            sub_req_id (int): 关联子需求ID
            user_name (str): 创建人昵称
        返回：
            dict: 保存结果
        """
        # 获取会话信息以获取 project_id
        session = await self._load_session_by_id(db=db, session_id=session_id)
        if not session:
            raise ValueError("会话不存在")
        if not self._has_session_permission(session, owner_user_id=owner_user_id, user_name=user_name):
            raise PermissionError("无权操作此会话")

        project_id = session.project_id

        # 获取当前最大用例编号（使用 FOR UPDATE 行锁，防止并发入库时编号重复）
        max_code_result = await db.execute(
            select(func.max(TestCase.case_code))
            .where(TestCase.project_id == project_id)
            .with_for_update()
        )
        max_code = max_code_result.scalar()
        current_num = 0
        if max_code:
            try:
                current_num = int(max_code.split("-")[-1])
            except (ValueError, IndexError):
                current_num = 0

        # 用例类型映射：文字 → 数字
        type_map = {
            "功能测试": 1, "性能测试": 2, "安全性测试": 3,
            "安全测试": 3, "回归测试": 4, "其他": 5,
            "接口测试": 1, "边界测试": 1, "异常测试": 1
        }

        saved_count = 0
        failed_count = 0
        case_codes = []

        for case_data in cases:
            try:
                current_num += 1
                case_code = f"TC-{current_num:06d}"

                # 合并步骤为文本
                steps = case_data.get("steps", [])
                steps_text = "\n".join(
                    [f"{s.get('step_no', i+1)}. {s.get('action', '')}" for i, s in enumerate(steps)]
                ) if steps else ""

                # 合并预期结果
                expected_text = "\n".join(
                    [f"{s.get('step_no', i+1)}. {s.get('expected', '')}" for i, s in enumerate(steps)]
                ) if steps else ""

                case_type_str = case_data.get("case_type", "功能测试")
                case_type_num = type_map.get(case_type_str, 5)

                new_case = TestCase(
                    case_code=case_code,
                    case_name=case_data.get("case_name", ""),
                    case_type=case_type_num,
                    case_level=case_data.get("case_level", "P1"),
                    case_status=0,
                    module_id=module_id,
                    req_id=req_id,
                    sub_req_id=sub_req_id,
                    project_id=project_id,
                    plan_id=plan_id,
                    pre_condition=case_data.get("pre_condition"),
                    steps=steps_text,
                    expected_result=expected_text,
                    remark=case_data.get("notes"),
                    create_by=user_name,
                    del_flag=0
                )
                db.add(new_case)
                case_codes.append(case_code)
                saved_count += 1
            except Exception as e:
                logger.error(f"保存用例失败: {e}")
                failed_count += 1

        await db.commit()

        return {
            "saved_count": saved_count,
            "failed_count": failed_count,
            "case_codes": case_codes
        }

    async def chat_with_agent(
        self,
        db: AsyncSession,
        session_id: int,
        message: str,
        user_id: str,
        attachment_context: str = "",
        owner_user_id: Optional[int] = None,
        user_name: Optional[str] = None,
    ) -> AsyncGenerator[str, None]:
        """
        通用 Agent 对话（SSE 流式）
        参数：
            db (AsyncSession): 数据库会话
            session_id (int): 会话ID
            message (str): 用户消息
            user_id (str): 用户ID
            attachment_context (str): 用户上传文件/链接解析后的文本内容
        返回：
            AsyncGenerator: SSE 事件流
        """
        # 获取会话信息
        session = await self._load_session_by_id(db=db, session_id=session_id)
        if not session:
            yield f'data: {json.dumps({"event": "error", "message": "会话不存在"}, ensure_ascii=False)}\n\n'
            return
        if not self._has_session_permission(session, owner_user_id=owner_user_id, user_name=user_name):
            yield f'data: {json.dumps({"event": "error", "message": "无权访问此会话"}, ensure_ascii=False)}\n\n'
            return

        if self._use_langgraph_engine():
            async for event in self._chat_with_langgraph(
                db=db,
                session=session,
                message=message,
                attachment_context=attachment_context,
            ):
                yield event
            return

        # 构建上下文（注入附件内容并持久化到会话）
        context_config = self._normalize_context_config(session.context_config)
        if attachment_context:
            context_config["attachment_context"] = attachment_context
            session.context_config = context_config
        full_context = await self.context_builder.build_full_context(
            db,
            context_config,
            query_text="；".join(
                str(point.get("name", "")).strip()
                for point in (session.confirmed_points_json or [])
                if str(point.get("name", "")).strip()
            ),
        )

        inputs = {
            "phase": "chat",
            "structured_context": full_context.get("structured_context", ""),
            "project_id": str(context_config.get("project_id", ""))
        }

        async for sse_event in self.dify_service.send_message_stream(
            message=message,
            user_id=user_id,
            conversation_id=session.dify_conversation_id,
            inputs=inputs
        ):
            yield sse_event

            # 更新 conversation_id
            if sse_event.startswith("data: ") and sse_event.strip() != "data: [DONE]":
                try:
                    data = json.loads(sse_event[6:])
                    if data.get("conversation_id") and not session.dify_conversation_id:
                        session.dify_conversation_id = data["conversation_id"]
                        await db.commit()
                except json.JSONDecodeError:
                    pass

    async def delete_session(
        self,
        db: AsyncSession,
        session_id: int,
        owner_user_id: Optional[int] = None,
        user_name: Optional[str] = None,
    ) -> None:
        """
        删除会话（软删除），支持 owner_user_id 权限校验
        参数：
            db (AsyncSession): 数据库会话
            session_id (int): 会话ID
            owner_user_id (int, optional): 归属用户ID，传入时校验权限
        返回：
            None
        """
        session = await self._load_session_by_id(db=db, session_id=session_id)
        if not session:
            raise LookupError("会话不存在")
        if not self._has_session_permission(session, owner_user_id=owner_user_id, user_name=user_name):
            raise PermissionError("无权操作此会话")
        session.del_flag = 1
        await db.commit()

    @staticmethod
    def _is_grouped_session_migration_pending(exc: Exception) -> bool:
        """
        判断分组会话列表查询异常是否属于预期的迁移未完成场景
        参数：
            exc (Exception): 数据库异常对象
        返回：
            bool: 是否允许按临时降级处理
        """
        error_text = f"{exc} {getattr(exc, 'orig', '') or ''}".lower()
        column_error_tokens = (
            "unknown column",
            "no such column",
            "undefined column",
            "has no column named",
        )
        expected_columns = ("session_title", "owner_user_id", "selected_model_id")
        return (
            any(token in error_text for token in column_error_tokens)
            and any(column in error_text for column in expected_columns)
        )

    async def get_grouped_session_list(
        self,
        db: AsyncSession,
        user_name: str,
        project_id: Optional[int] = None,
        owner_user_id: Optional[int] = None,
    ) -> dict:
        """
        按日期分组获取当前用户的会话列表（今天/昨天/本周/更早）
        优先使用 owner_user_id 进行权限隔离，兼容旧数据按 create_by 过滤
        参数：
            db (AsyncSession): 数据库会话
            user_name (str): 当前登录用户名
            project_id (int): 项目ID，为空时查全部
            owner_user_id (int, optional): 用户主键ID，用于权限隔离
        返回：
            dict: 按日期分组的会话列表
        """
        conditions = [
            AIGenerationSession.del_flag == 0,
        ]
        access_condition = self._build_session_access_condition(
            owner_user_id=owner_user_id,
            user_name=user_name,
        )
        if access_condition is not None:
            conditions.append(access_condition)
        if project_id is not None:
            conditions.append(AIGenerationSession.project_id == project_id)

        # [临时兼容] 数据库表缺失 session_title / owner_user_id / selected_model_id 列时降级返回空分组，
        # 保证首屏不 500。正式修复请执行：db_updates/add_session_title_owner_and_message_table.sql
        _empty_groups: dict = {"today": [], "yesterday": [], "this_week": [], "earlier": []}
        try:
            result = await db.execute(
                select(AIGenerationSession)
                .options(
                    defer(AIGenerationSession.test_points_json),
                    defer(AIGenerationSession.confirmed_points_json),
                    defer(AIGenerationSession.generated_cases_json),
                    defer(AIGenerationSession.quality_review_json),
                    defer(AIGenerationSession.automation_results_json),
                    defer(AIGenerationSession.context_budget_json),
                    defer(AIGenerationSession.compact_memory_json),
                    defer(AIGenerationSession.context_config),
                )
                .where(and_(*conditions))
                .order_by(desc(AIGenerationSession.create_time))
                .limit(200)
            )
            sessions = result.scalars().all()
        except (OperationalError, ProgrammingError) as _db_err:
            if not self._is_grouped_session_migration_pending(_db_err):
                raise
            logger.warning(
                "[MIGRATION_PENDING] get_grouped_session_list 降级返回空分组："
                "数据库表或字段缺失（session_title / owner_user_id / selected_model_id），"
                "请执行 db_updates/add_session_title_owner_and_message_table.sql 完成正式修复。"
                "降级原因：%s",
                _db_err,
            )
            await db.rollback()
            return _empty_groups

        now = datetime.now()
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        from datetime import timedelta
        yesterday_start = today_start - timedelta(days=1)
        week_start = today_start - timedelta(days=today_start.weekday())

        groups = {
            "today": [],
            "yesterday": [],
            "this_week": [],
            "earlier": [],
        }
        for s in sessions:
            summary = self._build_session_summary(s)
            ct = s.create_time
            if ct is None:
                groups["earlier"].append(summary)
            elif ct >= today_start:
                groups["today"].append(summary)
            elif ct >= yesterday_start:
                groups["yesterday"].append(summary)
            elif ct >= week_start:
                groups["this_week"].append(summary)
            else:
                groups["earlier"].append(summary)

        return groups

    def _build_available_model_item(
        self,
        model_id: str,
        provider: str,
        is_default: bool,
        model_name: str = "",
        context_window=None,
        input_cost=None,
        output_cost=None,
    ) -> dict:
        """
        构建统一结构的可用模型信息
        参数：
            model_id (str): 模型标识
            provider (str): 供应商标识
            is_default (bool): 是否为默认模型
            model_name (str): 模型展示名称
            context_window (Any): 上下文窗口大小
            input_cost (Any): 输入单价
            output_cost (Any): 输出单价
        返回：
            dict: 统一结构的模型信息
        """
        normalized_model_id = str(model_id or "").strip()
        normalized_model_name = str(model_name or normalized_model_id).strip() or normalized_model_id
        return {
            "model_id": normalized_model_id,
            "model_name": normalized_model_name,
            "provider": str(provider or "ofox").strip() or "ofox",
            "is_default": is_default,
            "context_window": context_window,
            "input_cost": input_cost,
            "output_cost": output_cost,
        }

    async def get_available_models(self) -> list:
        """
        获取当前供应商配置下的所有可用模型列表
        支持两种来源（按优先级）：
        1. Apollo 配置的模型元信息（LLM_MODELS_META，JSON 数组）
        2. 配置的主模型 + 回退模型列表（LLM_MODEL_NAME + LLM_FALLBACK_MODELS）
        参数：
            无
        返回：
            list: 可用模型列表，每项包含 model_id、model_name、provider、is_default 等字段
        """
        models = []
        seen_model_ids = set()
        provider = getattr(settings, "LLM_PROVIDER", "ofox")
        primary_model = str(getattr(settings, "LLM_MODEL_NAME", "") or "").strip()

        # ─── 优先级 1：Apollo 配置的模型元信息 ───
        models_meta_raw = str(getattr(settings, "LLM_MODELS_META", "") or "")
        if models_meta_raw.strip():
            try:
                models_meta = json.loads(models_meta_raw)
                if not isinstance(models_meta, list):
                    raise TypeError("LLM_MODELS_META 必须是 JSON 数组")

                for index, meta in enumerate(models_meta, start=1):
                    if not isinstance(meta, dict):
                        logger.warning(f"LLM_MODELS_META 第 {index} 项不是对象，已跳过")
                        continue

                    model_id = str(meta.get("model_id", "") or "").strip()
                    if not model_id:
                        logger.warning(f"LLM_MODELS_META 第 {index} 项缺少 model_id，已跳过")
                        continue

                    if model_id in seen_model_ids:
                        logger.warning(f"LLM_MODELS_META 中存在重复模型 {model_id}，已跳过重复项")
                        continue

                    models.append(
                        self._build_available_model_item(
                            model_id=model_id,
                            model_name=meta.get("display_name", model_id),
                            provider=provider,
                            is_default=model_id == primary_model,
                            context_window=meta.get("context_window"),
                            input_cost=meta.get("input_cost"),
                            output_cost=meta.get("output_cost"),
                        )
                    )
                    seen_model_ids.add(model_id)

                if models:
                    return models
                logger.warning("LLM_MODELS_META 已配置但未解析出有效模型，回退到配置字符串")
            except (json.JSONDecodeError, TypeError, ValueError) as e:
                logger.warning(f"解析 LLM_MODELS_META 失败，回退到配置字符串: {e}")

        # ─── 优先级 2：主模型 + 回退模型列表 ───
        if primary_model:
            models.append(
                self._build_available_model_item(
                    model_id=primary_model,
                    model_name=primary_model,
                    provider=provider,
                    is_default=True,
                )
            )
            seen_model_ids.add(primary_model)

        fallback_raw = getattr(settings, "LLM_FALLBACK_MODELS", "") or ""
        for raw_model in fallback_raw.split(","):
            model_id = raw_model.strip()
            if not model_id:
                continue
            if model_id in seen_model_ids:
                logger.warning(f"可用模型配置中存在重复模型 {model_id}，已跳过重复项")
                continue

            models.append(
                self._build_available_model_item(
                    model_id=model_id,
                    model_name=model_id,
                    provider=provider,
                    is_default=False,
                )
            )
            seen_model_ids.add(model_id)

        if not models:
            logger.warning("未配置任何可用模型，请检查 LLM_MODELS_META、LLM_MODEL_NAME 与 LLM_FALLBACK_MODELS")

        return models

    async def get_session_token_stats(
        self,
        db: AsyncSession,
        session_id: int,
        owner_user_id: Optional[int] = None,
        user_name: Optional[str] = None,
    ) -> dict:
        """
        获取指定会话的 Token 统计和资费信息
        优先聚合 ai_session_message 表，若无消息则回退到 context_budget_json
        参数：
            db (AsyncSession): 数据库会话
            session_id (int): 会话ID
            owner_user_id (int, optional): 归属用户ID，传入时校验权限
        返回：
            dict: 包含 token 统计和资费信息
        """
        session = await self._load_session_by_id(db=db, session_id=session_id)
        if not session:
            raise LookupError("会话不存在")

        if not self._has_session_permission(session, owner_user_id=owner_user_id, user_name=user_name):
            raise PermissionError("无权访问此会话")

        model_name = session.model_name or getattr(settings, "LLM_MODEL_NAME", "")
        context_budget = session.context_budget_json or {}
        compress_threshold = getattr(settings, "CONTEXT_COMPRESS_THRESHOLD", 0.70)

        # ─── 优先聚合消息表的真实 Token ───
        fallback_source = "message_table"
        try:
            msg_token_result = await db.execute(
                select(
                    func.coalesce(func.sum(AISessionMessage.input_tokens + AISessionMessage.output_tokens), 0)
                ).where(
                    and_(
                        AISessionMessage.session_id == session_id,
                        AISessionMessage.del_flag == 0,
                    )
                )
            )
            msg_used_tokens = int(msg_token_result.scalar() or 0)
        except Exception as exc:
            logger.warning("聚合消息表 Token 失败，session_id=%s: %s", session_id, exc)
            msg_used_tokens = 0

        # 若消息表无数据或聚合结果为 0，则回退到 context_budget_json
        if msg_used_tokens > 0:
            used_context_tokens = msg_used_tokens
        else:
            used_context_tokens = context_budget.get("used_tokens", 0)
            fallback_source = "context_budget_json"
            if used_context_tokens == 0:
                # 再兜底到 session.total_tokens
                used_context_tokens = session.total_tokens or 0
                fallback_source = "session_total_tokens"

        total_tokens = session.total_tokens or 0
        # 资费估算：按 $0.002 / 1K tokens 的通用比例
        estimated_cost = round(total_tokens * 0.000002, 6)

        # 确定 max_tokens：优先从 selected_model_id 对应的元信息获取
        max_context_tokens = await self._resolve_model_max_context(
            db=db,
            selected_model_id=session.selected_model_id,
            owner_user_id=session.owner_user_id or owner_user_id,
        )

        context_usage_pct = round(used_context_tokens / max_context_tokens * 100, 1) if max_context_tokens > 0 else 0

        return {
            "session_id": session_id,
            "model_name": model_name,
            "total_tokens": total_tokens,
            "estimated_cost": estimated_cost,
            "fallback_source": fallback_source,
            "legacy_fallback_used": fallback_source != "message_table",
            "context_window": {
                "used_tokens": used_context_tokens,
                "max_tokens": max_context_tokens,
                "usage_percent": min(context_usage_pct, 100.0),
                "auto_compress_at": int(max_context_tokens * compress_threshold),
                "compress_threshold_pct": int(compress_threshold * 100),
            },
        }

    async def _resolve_model_max_context(
        self,
        db: AsyncSession,
        selected_model_id: Optional[str] = None,
        owner_user_id: Optional[int] = None,
    ) -> int:
        """
        解析模型的最大上下文长度
        优先从 LLM_MODELS_META 匹配系统模型，再按 custom:{config_id} 查询自定义模型，回退到 settings.LLM_MAX_TOKENS
        参数：
            db (AsyncSession): 数据库会话
            selected_model_id (str, optional): 用户选择的模型标识
            owner_user_id (int, optional): 当前用户ID，用于约束自定义模型归属
        返回：
            int: 最大上下文 Token 数
        """
        default_max = getattr(settings, "LLM_MAX_TOKENS", 8192)
        if not selected_model_id:
            return default_max

        normalized_model_id = str(selected_model_id).strip()
        if normalized_model_id.startswith("custom:"):
            try:
                config_id = int(normalized_model_id.split(":", 1)[1])
                conditions = [
                    AICustomModelConfig.config_id == config_id,
                    AICustomModelConfig.del_flag == 0,
                    AICustomModelConfig.is_active == 1,
                ]
                if owner_user_id is not None:
                    conditions.append(AICustomModelConfig.owner_user_id == owner_user_id)
                result = await db.execute(
                    select(AICustomModelConfig.max_context_length).where(and_(*conditions))
                )
                custom_max_context = result.scalar_one_or_none()
                if custom_max_context:
                    return int(custom_max_context)
            except (ValueError, TypeError):
                logger.warning("自定义模型标识格式非法，selected_model_id=%s", selected_model_id)

        models_meta_raw = str(getattr(settings, "LLM_MODELS_META", "") or "")
        if models_meta_raw.strip():
            try:
                models_meta = json.loads(models_meta_raw)
                if isinstance(models_meta, list):
                    for meta in models_meta:
                        if isinstance(meta, dict) and str(meta.get("model_id", "")).strip() == normalized_model_id:
                            return int(meta.get("context_window") or meta.get("max_context_length") or default_max)
            except (json.JSONDecodeError, TypeError, ValueError):
                pass
        return default_max

    async def get_user_knowledge_list(
        self,
        db: AsyncSession,
        user_name: str,
    ) -> list:
        """
        获取当前用户上传过的知识库文档列表
        参数：
            db (AsyncSession): 数据库会话
            user_name (str): 当前登录用户名
        返回：
            list: 知识库文档列表
        """
        from backend_fastapi.models.ai_testcase_models import AIKnowledgeDocument
        result = await db.execute(
            select(AIKnowledgeDocument)
            .where(
                and_(
                    AIKnowledgeDocument.del_flag == 0,
                    AIKnowledgeDocument.create_by == user_name,
                )
            )
            .order_by(desc(AIKnowledgeDocument.create_time))
            .limit(100)
        )
        docs = result.scalars().all()
        return [doc.to_dict() for doc in docs]

    async def update_session_title(
        self,
        db: AsyncSession,
        session_id: int,
        title: str,
        owner_user_id: Optional[int] = None,
        user_name: Optional[str] = None,
    ) -> dict:
        """
        更新会话标题
        参数：
            db (AsyncSession): 数据库会话
            session_id (int): 会话ID
            title (str): 新标题
            owner_user_id (int, optional): 归属用户ID，传入时校验权限
        返回：
            dict: 包含最新 session_title 和 update_time
        """
        session = await self._load_session_by_id(db=db, session_id=session_id)
        if not session:
            raise LookupError("会话不存在")
        if not self._has_session_permission(session, owner_user_id=owner_user_id, user_name=user_name):
            raise PermissionError("无权操作此会话")
        session.session_title = title.strip()[:256]
        await db.commit()
        await db.refresh(session)
        return {
            "session_id": session.session_id,
            "session_title": session.session_title,
            "update_time": session.update_time.strftime('%Y-%m-%d %H:%M:%S') if session.update_time else None,
        }

    async def get_session_messages(
        self,
        db: AsyncSession,
        session_id: int,
        owner_user_id: Optional[int] = None,
        user_name: Optional[str] = None,
        page: int = 1,
        page_size: int = 100,
    ) -> dict:
        """
        获取会话历史消息列表
        参数：
            db (AsyncSession): 数据库会话
            session_id (int): 会话ID
            owner_user_id (int, optional): 归属用户ID，传入时校验权限
            page (int): 页码，默认 1
            page_size (int): 每页数量，默认 100
        返回：
            dict: 包含 items（消息列表）、total（总数）、legacy_fallback_used
        """
        # 先验证会话是否存在且归属正确
        session = await self._load_session_by_id(db=db, session_id=session_id)
        if not session:
            raise LookupError("会话不存在")
        if not self._has_session_permission(session, owner_user_id=owner_user_id, user_name=user_name):
            raise PermissionError("无权访问此会话")

        # 查询消息总数
        count_result = await db.execute(
            select(func.count()).select_from(AISessionMessage).where(
                and_(
                    AISessionMessage.session_id == session_id,
                    AISessionMessage.del_flag == 0,
                )
            )
        )
        total = count_result.scalar() or 0

        if total == 0:
            return {
                "items": [],
                "total": 0,
                "legacy_fallback_used": True,
            }

        # 查询消息列表（按创建时间升序）
        offset = (page - 1) * page_size
        msg_result = await db.execute(
            select(AISessionMessage).where(
                and_(
                    AISessionMessage.session_id == session_id,
                    AISessionMessage.del_flag == 0,
                )
            )
            .order_by(AISessionMessage.create_time)
            .offset(offset)
            .limit(page_size)
        )
        messages = msg_result.scalars().all()

        return {
            "items": [msg.to_dict() for msg in messages],
            "total": total,
            "legacy_fallback_used": False,
        }

    async def save_session_message(
        self,
        db: AsyncSession,
        session_id: int,
        role: str,
        content: str,
        message_type: str = "text",
        thinking: Optional[str] = None,
        input_tokens: int = 0,
        output_tokens: int = 0,
        model_name: Optional[str] = None,
        tool_calls_json: Optional[dict] = None,
        owner_user_id: Optional[int] = None,
        create_by: Optional[str] = None,
    ) -> AISessionMessage:
        """
        持久化单条会话消息
        参数：
            db (AsyncSession): 数据库会话
            session_id (int): 会话ID
            role (str): 消息角色（user / assistant / system）
            content (str): 消息正文
            message_type (str): 消息类型
            thinking (str, optional): AI 思考过程
            input_tokens (int): 输入 token 数
            output_tokens (int): 输出 token 数
            model_name (str, optional): 模型名称
            tool_calls_json (dict, optional): 工具调用记录
            owner_user_id (int, optional): 归属用户ID
            create_by (str, optional): 创建人
        返回：
            AISessionMessage: 消息记录对象
        """
        normalized_role = str(role or "").strip()
        if normalized_role not in {"user", "assistant", "system"}:
            raise ValueError("消息角色不合法，仅支持 user / assistant / system")

        normalized_message_type = str(message_type or "text").strip() or "text"
        normalized_message_type = {
            "chat": "text",
            "extract": "test-points",
            "generate": "generated-cases",
        }.get(normalized_message_type, normalized_message_type)
        if normalized_message_type not in {"text", "test-points", "generated-cases", "system"}:
            raise ValueError("消息类型不合法，仅支持 text / test-points / generated-cases / system")
        if normalized_role != "assistant" and normalized_message_type in {"test-points", "generated-cases"}:
            normalized_message_type = "text"
        if normalized_role == "system":
            normalized_message_type = "system"

        msg = AISessionMessage(
            session_id=session_id,
            role=normalized_role,
            content=content,
            message_type=normalized_message_type,
            thinking=thinking,
            input_tokens=max(int(input_tokens or 0), 0),
            output_tokens=max(int(output_tokens or 0), 0),
            model_name=model_name,
            tool_calls_json=tool_calls_json,
            owner_user_id=owner_user_id,
            create_by=create_by,
        )
        db.add(msg)
        await db.flush()
        return msg

    async def _generate_session_title(
        self,
        db: AsyncSession,
        session: AIGenerationSession,
        user_message: str,
    ) -> Optional[str]:
        """
        自动生成会话标题（不使用 LLM 调用）
        策略优先级：
          1. 若会话关联需求 req_ids 非空，取第一个需求名称
          2. 若有主附件 is_primary=true，取文件名（去扩展名）
          3. 兜底：截取用户首条消息前 30 个字符
        参数：
            db (AsyncSession): 数据库会话
            session (AIGenerationSession): 会话对象
            user_message (str): 用户首条消息
        返回：
            str | None: 生成的标题
        """
        if session.session_title:
            return session.session_title

        try:
            context_config = session.context_config or {}

            # 策略 1：关联需求名称
            req_ids = context_config.get("req_ids") or []
            if req_ids:
                from backend_fastapi.models.pm_models import Requirement
                req_result = await db.execute(
                    select(Requirement.req_name).where(Requirement.req_id == req_ids[0])
                )
                req_name = req_result.scalar_one_or_none()
                if req_name:
                    return f"{str(req_name).strip()[:60]} 测试分析"

            # 策略 2：主附件文件名
            attachments = context_config.get("attachments") or []
            for att in attachments:
                if isinstance(att, dict) and att.get("is_primary"):
                    filename = str(att.get("name") or "").strip()
                    if filename:
                        # 去掉扩展名
                        import os
                        name_no_ext = os.path.splitext(filename)[0]
                        return f"{name_no_ext[:60]} 测试分析"

            # 策略 3：截取用户消息前 30 字符
            if user_message and user_message.strip():
                return user_message.strip()[:30]

        except Exception as exc:
            logger.warning("自动生成会话标题失败，session_id=%s: %s", session.session_id, exc)

        return None
