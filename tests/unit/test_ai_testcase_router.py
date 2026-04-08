# -*- coding: utf-8 -*-
"""
AI 测试用例生成路由层回归测试

测试场景：
  1. 更新会话上下文接口成功返回统一响应结构
  2. 更新会话上下文接口遇到会话不存在时返回 404
  3. 更新会话上下文接口遇到未知异常时返回 500
"""

import os
import sys
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException


# 将项目根目录加入搜索路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend_fastapi.routes.AITestCase import AIGeneration_Router as router_module
from backend_fastapi.routes.AITestCase.schemas import UpdateSessionContextRequest


def build_mock_user():
    """
    构造模拟登录用户对象。
    参数：
        无
    返回：
        MagicMock: 含 user_id、nickname、username 的用户对象
    """
    user = MagicMock()
    user.user_id = 1001
    user.nickname = "测试用户"
    user.username = "tester"
    return user


@pytest.mark.asyncio
async def test_update_session_context_route_should_return_success_response(monkeypatch):
    """
    验证更新会话上下文接口成功时返回统一成功结构。
    参数：
        monkeypatch: pytest monkeypatch 工具
    返回：
        None: 通过断言验证返回码、消息和数据
    """
    expected_data = {
        "session_id": 1,
        "project_id": 101,
        "context_config": {
            "project_id": 101,
            "attachments": [
                {"name": "主文档", "text": "正文", "source_type": "file", "url": None, "is_primary": True}
            ]
        }
    }

    fake_service = MagicMock()
    fake_service.update_session_context = AsyncMock(return_value=expected_data)

    monkeypatch.setattr(router_module, "AITestCaseService", lambda: fake_service)

    request_data = UpdateSessionContextRequest(
        session_id=1,
        context_config={
            "project_id": 101,
            "attachments": [
                {"name": "主文档", "text": "正文", "source_type": "file", "is_primary": True}
            ]
        }
    )

    response = await router_module.update_session_context(
        req=request_data,
        db=AsyncMock(),
        current_user=build_mock_user()
    )

    assert response["code"] == 200
    assert response["msg"] == "会话上下文更新成功"
    assert response["data"] == expected_data
    fake_service.update_session_context.assert_awaited_once()


@pytest.mark.asyncio
async def test_update_session_context_route_should_raise_404_when_session_missing(monkeypatch):
    """
    验证更新会话上下文接口在会话不存在时抛出 404。
    参数：
        monkeypatch: pytest monkeypatch 工具
    返回：
        None: 通过断言验证 HTTPException 状态码和消息
    """
    fake_service = MagicMock()
    fake_service.update_session_context = AsyncMock(side_effect=ValueError("会话不存在"))

    monkeypatch.setattr(router_module, "AITestCaseService", lambda: fake_service)

    request_data = UpdateSessionContextRequest(
        session_id=999,
        context_config={
            "project_id": 101
        }
    )

    with pytest.raises(HTTPException) as exc_info:
        await router_module.update_session_context(
            req=request_data,
            db=AsyncMock(),
            current_user=build_mock_user()
        )

    assert exc_info.value.status_code == 404
    assert exc_info.value.detail == "会话不存在"


@pytest.mark.asyncio
async def test_update_session_context_route_should_raise_500_on_unexpected_error(monkeypatch):
    """
    验证更新会话上下文接口在未知异常时抛出 500。
    参数：
        monkeypatch: pytest monkeypatch 工具
    返回：
        None: 通过断言验证 HTTPException 状态码和错误消息
    """
    fake_service = MagicMock()
    fake_service.update_session_context = AsyncMock(side_effect=RuntimeError("数据库异常"))

    monkeypatch.setattr(router_module, "AITestCaseService", lambda: fake_service)

    request_data = UpdateSessionContextRequest(
        session_id=1,
        context_config={
            "project_id": 101
        }
    )

    with pytest.raises(HTTPException) as exc_info:
        await router_module.update_session_context(
            req=request_data,
            db=AsyncMock(),
            current_user=build_mock_user()
        )

    assert exc_info.value.status_code == 500
    assert "更新会话上下文失败" in exc_info.value.detail