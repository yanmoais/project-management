# -*- coding: utf-8 -*-
"""
AI 测试用例模块降级兼容性测试
功能：验证迁移脚本未执行时，grouped-list 与 models/available 接口不返回 500
执行：pytest backend_fastapi/Test_Case/test_ai_testcase_degradation.py -v
关联任务：20260417_0900_ai_testcase_entry_fix
"""

import sys
import os
import pytest
from unittest.mock import AsyncMock, MagicMock
from sqlalchemy.exc import OperationalError, ProgrammingError

# 将项目根目录加入路径
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if project_root not in sys.path:
    sys.path.insert(0, project_root)


# ─────────────────────────────────────────────────────────────
# 工具函数：构建一个当 execute() 被调用时抛出指定异常的 Mock 会话
# ─────────────────────────────────────────────────────────────

def _make_failing_db(exc: Exception) -> MagicMock:
    """
    构建一个 execute() 会抛出指定异常的 AsyncSession Mock
    参数：
        exc (Exception): 要抛出的异常实例
    返回：
        MagicMock: 模拟数据库会话
    """
    mock_db = MagicMock()
    mock_db.execute = AsyncMock(side_effect=exc)
    mock_db.rollback = AsyncMock(return_value=None)
    return mock_db


# ─────────────────────────────────────────────────────────────
# 1. get_grouped_session_list 降级测试
# ─────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_grouped_session_list_degrades_on_operational_error():
    """
    验证：当数据库缺少新增列时（OperationalError），
    get_grouped_session_list 应返回空分组字典，而非向上抛出异常
    """
    from backend_fastapi.services.AITestCase.ai_testcase_service import AITestCaseService

    mock_db = _make_failing_db(
        OperationalError(
            "Unknown column 'ai_generation_session.session_title' in 'field list'",
            None, None
        )
    )
    service = AITestCaseService.__new__(AITestCaseService)

    result = await service.get_grouped_session_list(
        db=mock_db,
        user_name="测试用户",
        project_id=None,
        owner_user_id=1,
    )

    assert isinstance(result, dict), "降级结果必须是 dict"
    assert set(result.keys()) == {"today", "yesterday", "this_week", "earlier"}, "降级结果必须包含四个分组键"
    for key in ("today", "yesterday", "this_week", "earlier"):
        assert result[key] == [], f"降级时 {key} 分组必须是空列表"
    mock_db.rollback.assert_awaited_once(), "降级时必须调用 rollback 清理会话状态"


@pytest.mark.asyncio
async def test_grouped_session_list_degrades_on_programming_error():
    """
    验证：当缺失新增列并以 ProgrammingError 形式暴露时，
    get_grouped_session_list 应返回空分组字典，而非向上抛出异常
    """
    from backend_fastapi.services.AITestCase.ai_testcase_service import AITestCaseService

    mock_db = _make_failing_db(
        ProgrammingError(
            "Unknown column 'ai_generation_session.owner_user_id' in 'where clause'",
            None, None
        )
    )
    service = AITestCaseService.__new__(AITestCaseService)

    result = await service.get_grouped_session_list(
        db=mock_db,
        user_name="测试用户",
        project_id=1,
        owner_user_id=2,
    )

    assert isinstance(result, dict)
    assert all(result[k] == [] for k in ("today", "yesterday", "this_week", "earlier"))
    mock_db.rollback.assert_awaited_once(), "降级时必须调用 rollback 清理会话状态"


@pytest.mark.asyncio
async def test_grouped_session_list_reraises_non_migration_operational_error():
    """
    验证：当数据库出现非迁移类故障时，
    get_grouped_session_list 不得伪装成空分组成功响应
    """
    from backend_fastapi.services.AITestCase.ai_testcase_service import AITestCaseService

    mock_db = _make_failing_db(
        OperationalError(
            "Lost connection to MySQL server during query",
            None, None
        )
    )
    service = AITestCaseService.__new__(AITestCaseService)

    with pytest.raises(OperationalError):
        await service.get_grouped_session_list(
            db=mock_db,
            user_name="测试用户",
            project_id=None,
            owner_user_id=1,
        )

    mock_db.rollback.assert_not_awaited(), "非降级错误不得走空分组回退路径"


# ─────────────────────────────────────────────────────────────
# 2. get_user_custom_models_for_available 降级测试
# ─────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_custom_models_for_available_degrades_on_programming_error():
    """
    验证：当 ai_custom_model_config 表不存在时（ProgrammingError），
    get_user_custom_models_for_available 应返回空列表，而非向上抛出异常
    """
    from backend_fastapi.services.AITestCase.custom_model_service import CustomModelService

    mock_db = _make_failing_db(
        ProgrammingError(
            "Table 'app_db.ai_custom_model_config' doesn't exist",
            None, None
        )
    )

    result = await CustomModelService.get_user_custom_models_for_available(
        db=mock_db,
        owner_user_id=1,
    )

    assert result == [], "表不存在时必须返回空列表"
    mock_db.rollback.assert_awaited_once(), "降级时必须调用 rollback"


@pytest.mark.asyncio
async def test_custom_models_for_available_degrades_on_operational_error():
    """
    验证：当 owner_user_id 字段类型不兼容时（OperationalError），
    get_user_custom_models_for_available 应返回空列表，而非向上抛出异常
    """
    from backend_fastapi.services.AITestCase.custom_model_service import CustomModelService

    mock_db = _make_failing_db(
        OperationalError(
            "Incorrect integer value",
            None, None
        )
    )

    result = await CustomModelService.get_user_custom_models_for_available(
        db=mock_db,
        owner_user_id=99,
    )

    assert result == []
    mock_db.rollback.assert_awaited_once(), "降级时必须调用 rollback"


@pytest.mark.asyncio
async def test_custom_models_for_available_reraises_non_migration_programming_error():
    """
    验证：当查询失败原因与迁移未执行无关时，
    get_user_custom_models_for_available 不得伪装成空列表
    """
    from backend_fastapi.services.AITestCase.custom_model_service import CustomModelService

    mock_db = _make_failing_db(
        ProgrammingError(
            "You have an error in your SQL syntax",
            None, None
        )
    )

    with pytest.raises(ProgrammingError):
        await CustomModelService.get_user_custom_models_for_available(
            db=mock_db,
            owner_user_id=99,
        )

    mock_db.rollback.assert_not_awaited(), "非降级错误不得走空列表回退路径"


# ─────────────────────────────────────────────────────────────
# 3. 正常路径冒烟测试（数据库查询成功时不受影响）
# ─────────────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_custom_models_for_available_returns_list_on_success():
    """
    验证：数据库查询正常时，get_user_custom_models_for_available 正常返回模型列表
    """
    from backend_fastapi.services.AITestCase.custom_model_service import CustomModelService
    from backend_fastapi.models.ai_testcase_models import AICustomModelConfig
    from datetime import datetime

    # 构造一条 Mock 模型配置
    mock_cfg = MagicMock(spec=AICustomModelConfig)
    mock_cfg.config_id = 1
    mock_cfg.model_display_name = "GPT-4 测试"
    mock_cfg.model_identifier = "gpt-4-test"
    mock_cfg.provider_name = "OpenAI"
    mock_cfg.is_default = 0
    mock_cfg.max_context_length = 128000
    mock_cfg.create_time = datetime(2026, 4, 17)

    mock_scalars = MagicMock()
    mock_scalars.all = MagicMock(return_value=[mock_cfg])
    mock_result = MagicMock()
    mock_result.scalars = MagicMock(return_value=mock_scalars)

    mock_db = MagicMock()
    mock_db.execute = AsyncMock(return_value=mock_result)
    mock_db.rollback = AsyncMock(return_value=None)

    result = await CustomModelService.get_user_custom_models_for_available(
        db=mock_db,
        owner_user_id=1,
    )

    assert len(result) == 1, "正常路径应返回 1 条模型"
    assert result[0]["model_name"] == "GPT-4 测试"
    assert result[0]["is_custom"] is True
    mock_db.rollback.assert_not_awaited(), "正常路径不应触发 rollback"
