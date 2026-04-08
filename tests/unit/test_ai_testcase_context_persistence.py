# -*- coding: utf-8 -*-
"""
AI 测试用例生成上下文持久化回归测试

测试场景：
  1. 附件上下文拼装时，主分析材料优先输出
  2. 完整上下文构建时，在未显式传入附件上下文时回退使用附件列表
  3. 上下文归一化时，保证主分析材料唯一且可自动补齐
  4. 第二阶段生成用例时，继续使用会话中已持久化的上下文配置
"""

import json
import os
import sys
from unittest.mock import AsyncMock, MagicMock

import pytest


# 将项目根目录加入搜索路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend_fastapi.services.AITestCase.attachment_service import AttachmentService
from backend_fastapi.services.AITestCase.context_builder_service import ContextBuilderService
from backend_fastapi.services.AITestCase.ai_testcase_service import AITestCaseService
from backend_fastapi.services.AITestCase.dify_agent_service import DifyAgentService


def test_build_attachment_context_should_prioritize_primary_material():
    """
    验证附件上下文拼装时，主分析材料优先输出。
    参数：
        无
    返回：
        None: 通过断言验证主分析材料和辅助材料的输出顺序
    """
    attachment_service = AttachmentService()

    context_text = attachment_service.build_attachment_context([
        {
            "name": "辅助说明文档",
            "text": "这里是辅助内容",
            "source_type": "file",
            "is_primary": False
        },
        {
            "name": "飞书需求文档",
            "text": "这里是主分析正文",
            "source_type": "url",
            "url": "https://feishu.cn/docx/primary",
            "is_primary": True
        }
    ])

    assert "### 主分析材料：链接 - 飞书需求文档（https://feishu.cn/docx/primary）" in context_text
    assert "这里是主分析正文" in context_text
    assert "这里是辅助内容" in context_text
    assert context_text.index("### 主分析材料") < context_text.index("### 辅助参考材料")


@pytest.mark.asyncio
async def test_build_full_context_should_fallback_to_attachments_when_attachment_context_missing():
    """
    验证完整上下文构建时，未显式传入附件上下文也会使用附件列表回退生成。
    参数：
        无
    返回：
        None: 通过断言验证附件上下文已被拼装进 structured_context
    """
    context_builder = ContextBuilderService()
    mock_db = AsyncMock()

    result = await context_builder.build_full_context(
        db=mock_db,
        context_config={
            "attachments": [
                {
                    "name": "需求说明",
                    "text": "附件中的业务正文",
                    "source_type": "file",
                    "is_primary": True
                }
            ]
        }
    )

    assert "主分析材料" in result["attachment_context"]
    assert "附件中的业务正文" in result["attachment_context"]
    assert "附件中的业务正文" in result["structured_context"]
    assert mock_db.execute.await_count == 0


@pytest.mark.asyncio
async def test_build_testcase_context_should_include_selected_global_case_when_project_not_match():
    """
    验证构建历史用例上下文时，已选择的全局用例不受项目ID限制。
    参数：
        无
    返回：
        None: 通过断言验证指定用例被纳入上下文
    """
    context_builder = ContextBuilderService()

    mock_case = MagicMock()
    mock_case.case_code = "TC-000002"
    mock_case.case_name = "新增菜单页面：盘点管理"
    mock_case.case_type = 1
    mock_case.case_level = "P1"
    mock_case.pre_condition = "已存在资产管理项目"
    mock_case.steps = "1. 进入盘点管理页面"
    mock_case.expected_result = "页面展示正常"

    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = [mock_case]

    mock_db = AsyncMock()
    mock_db.execute = AsyncMock(return_value=mock_result)

    context_text = await context_builder.build_testcase_context(
        db=mock_db,
        project_id=7,
        case_ids=[2]
    )

    executed_statement = str(mock_db.execute.await_args.args[0])

    assert "新增菜单页面：盘点管理" in context_text
    assert "TC-000002" in context_text
    assert "test_case.case_id IN" in executed_statement
    assert "test_case.project_id =" not in executed_statement


def test_normalize_context_config_should_keep_only_one_primary_attachment():
    """
    验证上下文归一化时，只保留一个主分析材料标记。
    参数：
        无
    返回：
        None: 通过断言验证仅第一个主分析材料保留主标记
    """
    ai_service = AITestCaseService()

    normalized = ai_service._normalize_context_config({
        "attachments": [
            {"name": "材料A", "text": "A", "is_primary": True},
            {"name": "材料B", "text": "B", "is_primary": True}
        ]
    })

    primary_count = sum(1 for item in normalized["attachments"] if item["is_primary"])
    assert primary_count == 1
    assert normalized["attachments"][0]["is_primary"] is True
    assert normalized["attachments"][1]["is_primary"] is False


def test_normalize_context_config_should_assign_first_primary_when_missing():
    """
    验证上下文归一化时，如果没有主分析材料，会自动将首个附件设为主分析材料。
    参数：
        无
    返回：
        None: 通过断言验证自动补齐主分析材料
    """
    ai_service = AITestCaseService()

    normalized = ai_service._normalize_context_config({
        "attachments": [
            {"name": "材料A", "text": "A"},
            {"name": "材料B", "text": "B"}
        ]
    })

    assert normalized["attachments"][0]["is_primary"] is True
    assert normalized["attachments"][1]["is_primary"] is False


@pytest.mark.asyncio
async def test_generate_cases_should_use_persisted_context_config_from_session():
    """
    验证第二阶段生成用例时，会继续使用会话中已持久化的上下文配置。
    参数：
        无
    返回：
        None: 通过断言验证 build_full_context 接收到会话持久化的附件配置
    """
    ai_service = AITestCaseService()

    mock_session = MagicMock()
    mock_session.session_id = 1
    mock_session.status = "confirmed"
    mock_session.total_tokens = 0
    mock_session.dify_conversation_id = "conv-001"
    mock_session.confirmed_points_json = [
        {"point_code": "TP-001", "name": "登录成功"}
    ]
    mock_session.context_config = {
        "project_id": 101,
        "req_ids": [],
        "sub_req_ids": [],
        "defect_ids": [],
        "case_ids": [],
        "doc_ids": [],
        "knowledge_doc_ids": {},
        "attachment_context": "",
        "attachments": [
            {
                "name": "本地需求文档",
                "text": "本地正文",
                "source_type": "file",
                "is_primary": False
            },
            {
                "name": "飞书主文档",
                "text": "飞书正文",
                "source_type": "url",
                "url": "https://feishu.cn/docx/primary",
                "is_primary": True
            }
        ]
    }
    mock_session.generated_cases_json = None

    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_session

    mock_db = AsyncMock()
    mock_db.execute = AsyncMock(return_value=mock_result)
    mock_db.commit = AsyncMock()

    ai_service.context_builder.build_full_context = AsyncMock(
        return_value={"structured_context": "持久化附件上下文"}
    )

    async def fake_send_message_stream(message, user_id, conversation_id, inputs):
        """
        模拟 Dify 流式返回。
        参数：
            message (str): 发送消息
            user_id (str): 用户ID
            conversation_id (str): 会话ID
            inputs (dict): 模型输入
        返回：
            异步生成器: SSE 数据流
        """
        assert message.startswith("请根据以下已确认的 1 个测试点")
        assert user_id == "tester-001"
        assert conversation_id == "conv-001"
        assert inputs["structured_context"] == "持久化附件上下文"
        assert json.loads(inputs["confirmed_test_points"])[0]["point_code"] == "TP-001"

        generated_content = """```json
    {"test_cases":[{"case_name":"登录成功用例"}]}
    ```"""

        yield f'data: {json.dumps({"event": "message", "content": generated_content}, ensure_ascii=False)}\n\n'
        yield f'data: {json.dumps({"event": "message_end", "total_tokens": 18}, ensure_ascii=False)}\n\n'

    ai_service.dify_service.send_message_stream = fake_send_message_stream

    collected_events = []
    async for event in ai_service.generate_cases(
        db=mock_db,
        session_id=1,
        user_id="tester-001"
    ):
        collected_events.append(event)

    ai_service.context_builder.build_full_context.assert_awaited_once()
    persisted_context = ai_service.context_builder.build_full_context.await_args.args[1]

    assert persisted_context["project_id"] == 101
    assert sum(1 for item in persisted_context["attachments"] if item["is_primary"]) == 1
    assert any(
        item["name"] == "飞书主文档" and item["is_primary"]
        for item in persisted_context["attachments"]
    )
    assert mock_session.status == "completed"
    assert mock_session.total_tokens == 18
    assert mock_session.generated_cases_json == [{"case_name": "登录成功用例"}]
    assert mock_db.commit.await_count == 2
    assert any("generated_cases" in event for event in collected_events)


@pytest.mark.asyncio
async def test_dify_service_should_return_error_event_when_key_missing(monkeypatch):
    """
    验证未配置 Dify Key 时，服务返回配置缺失错误事件。
    参数：
        monkeypatch: pytest monkeypatch 工具
    返回：
        None: 通过断言验证返回 error 事件和配置提示信息
    """
    monkeypatch.setattr("backend_fastapi.services.AITestCase.dify_agent_service.settings.DIFY_BASE_URL", "http://localhost/v1")
    monkeypatch.setattr("backend_fastapi.services.AITestCase.dify_agent_service.settings.DIFY_API_KEY", "")

    dify_service = DifyAgentService()

    events = []
    async for event in dify_service.send_message_stream(
        message="请提炼测试点",
        user_id="tester-001",
        inputs={
            "phase": "extract_points",
            "structured_context": "### 需求：100000002 - 资产系统-自助盘点"
        }
    ):
        events.append(event)

    merged = "".join(events)

    assert '"event": "error"' in merged
    assert "AI 服务未配置 DIFY_API_KEY，请联系管理员在 Apollo 配置中心完成配置" in merged