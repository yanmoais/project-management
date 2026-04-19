# -*- coding: utf-8 -*-
"""
上下文快照服务
负责保存和读取 AI 测试用例生成过程中的上下文摘要快照
"""

import logging
from typing import Any, Optional

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend_fastapi.models.ai_testcase_models import AIContextSnapshot, AIGenerationSession

logger = logging.getLogger(__name__)


class ContextSnapshotService:
    """
    上下文快照服务
    负责压缩摘要的生成、持久化和查询
    """

    def _estimate_tokens(self, summary_text: str) -> int:
        """
        估算摘要 Token 数量
        参数：
            summary_text (str): 摘要内容
        返回：
            int: 估算Token数
        """
        return max(1, len(summary_text or "") // 4)

    def _serialize_snapshot(self, snapshot: AIContextSnapshot) -> dict[str, Any]:
        """
        将快照模型转换为接口响应结构
        参数：
            snapshot (AIContextSnapshot): 快照模型对象
        返回：
            dict: 接口响应结构
        """
        snapshot_data = snapshot.to_dict()
        snapshot_data["source_refs"] = snapshot_data.get("source_refs_json")
        return snapshot_data

    def _build_source_refs(self, session: AIGenerationSession) -> dict[str, Any]:
        """
        构建来源引用信息
        参数：
            session (AIGenerationSession): 会话对象
        返回：
            dict: 来源引用信息
        """
        context_config = session.context_config or {}
        return {
            "project_id": session.project_id,
            "req_ids": context_config.get("req_ids", []),
            "sub_req_ids": context_config.get("sub_req_ids", []),
            "defect_ids": context_config.get("defect_ids", []),
            "case_ids": context_config.get("case_ids", []),
            "doc_ids": context_config.get("doc_ids", []),
        }

    def _build_summary_text(
        self,
        session: AIGenerationSession,
        phase: str,
        extracted_test_points: Optional[list[dict[str, Any]]] = None,
        generated_cases: Optional[list[dict[str, Any]]] = None,
    ) -> str:
        """
        生成快照摘要文本
        参数：
            session (AIGenerationSession): 会话对象
            phase (str): 当前阶段
            extracted_test_points (list[dict] | None): 测试点列表
            generated_cases (list[dict] | None): 用例列表
        返回：
            str: 摘要文本
        """
        extracted_test_points = extracted_test_points or []
        generated_cases = generated_cases or []

        summary_lines = [
            f"会话编号：{session.session_code}",
            f"当前阶段：{phase}",
            f"会话状态：{session.status}",
        ]

        if session.project_id is not None:
            summary_lines.append(f"关联项目：{session.project_id}")

        if extracted_test_points:
            summary_lines.append(f"测试点数量：{len(extracted_test_points)}")
            for point in extracted_test_points[:5]:
                summary_lines.append(f"- 测试点：{point.get('point_code', '')} {point.get('name', '')}".strip())

        if generated_cases:
            summary_lines.append(f"生成用例数量：{len(generated_cases)}")
            for case in generated_cases[:5]:
                summary_lines.append(f"- 用例：{case.get('case_name', '')}".strip())

        compact_memory = session.compact_memory_json or {}
        compact_summary = compact_memory.get("summary") if isinstance(compact_memory, dict) else None
        if compact_summary:
            summary_lines.append("压缩记忆：")
            summary_lines.append(str(compact_summary))

        return "\n".join(line for line in summary_lines if line)

    async def save_session_snapshot(
        self,
        db: AsyncSession,
        session: AIGenerationSession,
        phase: str,
        extracted_test_points: Optional[list[dict[str, Any]]] = None,
        generated_cases: Optional[list[dict[str, Any]]] = None,
    ) -> dict:
        """
        保存会话快照
        参数：
            db (AsyncSession): 数据库会话
            session (AIGenerationSession): 会话对象
            phase (str): 当前阶段
            extracted_test_points (list[dict] | None): 测试点列表
            generated_cases (list[dict] | None): 用例列表
        返回：
            dict: 已保存快照信息
        """
        summary_text = self._build_summary_text(
            session=session,
            phase=phase,
            extracted_test_points=extracted_test_points,
            generated_cases=generated_cases,
        )
        snapshot = AIContextSnapshot(
            session_id=session.session_id,
            phase=phase,
            summary_text=summary_text,
            source_refs_json=self._build_source_refs(session),
            token_estimate=self._estimate_tokens(summary_text),
        )
        db.add(snapshot)
        await db.commit()
        await db.refresh(snapshot)
        return self._serialize_snapshot(snapshot)

    async def validate_session_exists(self, db: AsyncSession, session_id: int) -> None:
        """
        校验会话是否存在且未删除
        参数：
            db (AsyncSession): 数据库会话
            session_id (int): 会话ID
        返回：
            None
        """
        result = await db.execute(
            select(AIGenerationSession.session_id).where(
                AIGenerationSession.session_id == session_id,
                AIGenerationSession.del_flag == 0,
            )
        )
        if result.scalar_one_or_none() is None:
            raise ValueError("会话不存在")

    async def get_latest_snapshot(self, db: AsyncSession, session_id: int) -> Optional[dict]:
        """
        获取最新上下文快照
        参数：
            db (AsyncSession): 数据库会话
            session_id (int): 会话ID
        返回：
            dict | None: 最新快照信息
        """
        result = await db.execute(
            select(AIContextSnapshot)
            .where(AIContextSnapshot.session_id == session_id)
            .order_by(desc(AIContextSnapshot.snapshot_id))
            .limit(1)
        )
        snapshot = result.scalar_one_or_none()
        if not snapshot:
            return None
        return self._serialize_snapshot(snapshot)

    async def get_latest_snapshot_with_validation(self, db: AsyncSession, session_id: int) -> dict[str, Any]:
        """
        获取带会话校验的最新上下文快照
        参数：
            db (AsyncSession): 数据库会话
            session_id (int): 会话ID
        返回：
            dict: 最新快照信息
        """
        await self.validate_session_exists(db=db, session_id=session_id)
        snapshot = await self.get_latest_snapshot(db=db, session_id=session_id)
        if not snapshot:
            raise LookupError("未找到上下文快照")
        return snapshot
