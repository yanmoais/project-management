# -*- coding: utf-8 -*-
"""
AI 测试用例生成 — 核心业务服务
管理生成会话、测试点提取与审核、用例生成与入库等完整业务流程
"""

import json
import logging
import uuid
from datetime import datetime
from typing import AsyncGenerator, Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, func, desc, and_
from backend_fastapi.models.ai_testcase_models import (
    AIGenerationSession, AIGenerationTestPoint
)
from backend_fastapi.models.test_mgt_models import TestCase
from backend_fastapi.services.AITestCase.dify_agent_service import DifyAgentService
from backend_fastapi.services.AITestCase.context_builder_service import ContextBuilderService

logger = logging.getLogger(__name__)


class AITestCaseService:
    """
    AI 测试用例生成核心服务
    管理生成会话、测试点审核、用例入库等完整业务流程
    """

    def __init__(self):
        """
        初始化服务，创建 Dify 和上下文构建依赖
        """
        self.dify_service = DifyAgentService()
        self.context_builder = ContextBuilderService()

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
            "project_id": session.project_id,
            "dify_conversation_id": session.dify_conversation_id,
            "status": session.status,
            "trigger_type": session.trigger_type,
            "model_name": session.model_name,
            "total_tokens": session.total_tokens,
            "create_by": session.create_by,
            "create_time": session.create_time.strftime('%Y-%m-%d %H:%M:%S') if session.create_time else None,
            "update_time": session.update_time.strftime('%Y-%m-%d %H:%M:%S') if session.update_time else None,
            "del_flag": session.del_flag
        }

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
        context_config = self._normalize_context_config(context_config)

        new_session = AIGenerationSession(
            session_code=session_code,
            project_id=project_id,
            status="init",
            trigger_type="manual",
            context_config=context_config,
            create_by=user_name,
            model_name=f"user:{user_id}"
        )
        db.add(new_session)
        await db.commit()
        await db.refresh(new_session)

        return {
            "session_id": new_session.session_id,
            "session_code": new_session.session_code,
            "dify_conversation_id": new_session.dify_conversation_id,
            "context_config": new_session.context_config,
            "project_id": new_session.project_id,
            "status": new_session.status
        }

    async def get_session_list(
        self,
        db: AsyncSession,
        project_id: int = None,
        user_name: str = None,
        page: int = 1,
        page_size: int = 20
    ) -> dict:
        """
        获取会话列表（分页），支持按用户筛选
        参数：
            db (AsyncSession): 数据库会话
            project_id (int): 项目ID，为空时查全部
            user_name (str): 创建人姓名，用于用户级别筛选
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
        if user_name is not None:
            conditions.append(AIGenerationSession.create_by == user_name)

        # 查询总数
        count_result = await db.execute(
            select(func.count()).select_from(AIGenerationSession).where(and_(*conditions))
        )
        total = count_result.scalar()

        # 查询分页数据
        offset = (page - 1) * page_size
        result = await db.execute(
            select(AIGenerationSession)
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
        session_id: int
    ) -> Optional[dict]:
        """
        获取会话详情
        参数：
            db (AsyncSession): 数据库会话
            session_id (int): 会话ID
        返回：
            dict: 会话详情，不存在返回 None
        """
        result = await db.execute(
            select(AIGenerationSession).where(
                and_(
                    AIGenerationSession.session_id == session_id,
                    AIGenerationSession.del_flag == 0
                )
            )
        )
        session = result.scalar_one_or_none()
        if not session:
            return None
        data = session.to_dict()
        data["context_config"] = self._normalize_context_config(data.get("context_config"))
        return data

    async def update_session_context(
        self,
        db: AsyncSession,
        session_id: int,
        context_config: dict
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
        result = await db.execute(
            select(AIGenerationSession).where(
                and_(
                    AIGenerationSession.session_id == session_id,
                    AIGenerationSession.del_flag == 0
                )
            )
        )
        session = result.scalar_one_or_none()
        if not session:
            raise ValueError("会话不存在")

        normalized_context = self._normalize_context_config(context_config)
        session.context_config = normalized_context
        session.project_id = normalized_context.get("project_id")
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
        attachment_context: str = ""
    ) -> AsyncGenerator[str, None]:
        """
        阶段1：提取测试点（SSE 流式）
        向 Dify 发送请求，携带结构化上下文，流式返回测试点提取结果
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
        result = await db.execute(
            select(AIGenerationSession).where(AIGenerationSession.session_id == session_id)
        )
        session = result.scalar_one_or_none()
        if not session:
            yield f'data: {json.dumps({"event": "error", "message": "会话不存在"}, ensure_ascii=False)}\n\n'
            return

        # 更新会话状态为提取中
        session.status = "extracting"
        await db.commit()

        # 构建上下文（注入附件内容并持久化到会话）
        context_config = self._normalize_context_config(session.context_config)
        if attachment_context:
            context_config["attachment_context"] = attachment_context
            session.context_config = context_config
        full_context = await self.context_builder.build_full_context(db, context_config)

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
        session_id: int
    ) -> list:
        """
        获取指定会话的测试点列表
        参数：
            db (AsyncSession): 数据库会话
            session_id (int): 会话ID
        返回：
            list: 测试点列表
        """
        result = await db.execute(
            select(AIGenerationTestPoint)
            .where(AIGenerationTestPoint.session_id == session_id)
            .order_by(AIGenerationTestPoint.point_code)
        )
        points = result.scalars().all()
        return [p.to_dict() for p in points]

    async def confirm_test_points(
        self,
        db: AsyncSession,
        session_id: int,
        confirmed_points: List[dict]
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
        # 先将该会话下所有测试点标记为删除
        await db.execute(
            update(AIGenerationTestPoint)
            .where(AIGenerationTestPoint.session_id == session_id)
            .values(is_confirmed=2)
        )

        # 根据确认列表更新或新增测试点
        confirmed_count = 0
        for point_data in confirmed_points:
            # 尝试查找已有的测试点
            result = await db.execute(
                select(AIGenerationTestPoint).where(
                    and_(
                        AIGenerationTestPoint.session_id == session_id,
                        AIGenerationTestPoint.point_code == point_data.get("point_code", "")
                    )
                )
            )
            existing_point = result.scalar_one_or_none()

            if existing_point:
                # 更新已有测试点为已确认
                existing_point.is_confirmed = 1
                existing_point.name = point_data.get("name", existing_point.name)
                existing_point.description = point_data.get("description", existing_point.description)
                existing_point.category = point_data.get("category", existing_point.category)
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
        result = await db.execute(
            select(AIGenerationSession).where(AIGenerationSession.session_id == session_id)
        )
        session = result.scalar_one_or_none()
        if session:
            session.confirmed_points_json = confirmed_points
            session.status = "confirmed"

        await db.commit()

        return {
            "confirmed_count": confirmed_count,
            "session_id": session_id
        }

    async def generate_cases(
        self,
        db: AsyncSession,
        session_id: int,
        user_id: str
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
        result = await db.execute(
            select(AIGenerationSession).where(AIGenerationSession.session_id == session_id)
        )
        session = result.scalar_one_or_none()
        if not session:
            yield f'data: {json.dumps({"event": "error", "message": "会话不存在"}, ensure_ascii=False)}\n\n'
            return

        # 获取已确认的测试点
        confirmed_points = session.confirmed_points_json
        if not confirmed_points:
            yield f'data: {json.dumps({"event": "error", "message": "没有已确认的测试点"}, ensure_ascii=False)}\n\n'
            return

        # 更新会话状态
        session.status = "generating"
        await db.commit()

        # 构建上下文（使用会话中已持久化的附件和左侧参考配置）
        context_config = self._normalize_context_config(session.context_config)
        full_context = await self.context_builder.build_full_context(db, context_config)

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

        message = f"请根据以下已确认的 {len(confirmed_points)} 个测试点，生成完整的测试用例。"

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
        user_name: str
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
        result = await db.execute(
            select(AIGenerationSession).where(AIGenerationSession.session_id == session_id)
        )
        session = result.scalar_one_or_none()
        if not session:
            raise ValueError("会话不存在")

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
        attachment_context: str = ""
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
        result = await db.execute(
            select(AIGenerationSession).where(AIGenerationSession.session_id == session_id)
        )
        session = result.scalar_one_or_none()
        if not session:
            yield f'data: {json.dumps({"event": "error", "message": "会话不存在"}, ensure_ascii=False)}\n\n'
            return

        # 构建上下文（注入附件内容并持久化到会话）
        context_config = self._normalize_context_config(session.context_config)
        if attachment_context:
            context_config["attachment_context"] = attachment_context
            session.context_config = context_config
        full_context = await self.context_builder.build_full_context(db, context_config)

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
        session_id: int
    ) -> None:
        """
        删除会话（软删除）
        参数：
            db (AsyncSession): 数据库会话
            session_id (int): 会话ID
        返回：
            None
        """
        await db.execute(
            update(AIGenerationSession)
            .where(AIGenerationSession.session_id == session_id)
            .values(del_flag=1)
        )
        await db.commit()
