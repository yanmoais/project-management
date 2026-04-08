# -*- coding: utf-8 -*-
"""
工作流分支子任务创建与角色同步逻辑的单元测试

测试场景：
  1. branch_group 节点不参与需求状态流转，current_status 保持上一节点值
  2. branch 子节点不同步实体状态
  3. 角色已分配时创建子任务并发送通知
  4. 角色未分配时创建空指派子任务
  5. 幂等性：已有子任务不重复创建
  6. 角色变更后同步子任务
  7. 无关联子任务时角色同步安全退出
  8. _check_trigger_edges 发现 trigger 出边时自动流转
  9. _check_trigger_edges 无 trigger 出边时安全退出
"""

import json
import sys
import os
import pytest
from unittest.mock import AsyncMock, MagicMock
from datetime import datetime

# 将项目根目录加入搜索路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


# ---------------------------------------------------------------------------
# 辅助工具：构造 Mock 对象
# ---------------------------------------------------------------------------

class MockScalarsResult:
    """模拟 scalars().all() 返回"""
    def __init__(self, items):
        self._items = items

    def all(self):
        return self._items


class MockScalarResult:
    """模拟 scalar_one_or_none() / scalar() 返回"""
    def __init__(self, value):
        self._value = value

    def scalar_one_or_none(self):
        return self._value

    def scalar(self):
        return self._value

    def scalars(self):
        return MockScalarsResult(self._value if isinstance(self._value, list) else [])


def make_mock_node(node_id, node_name, node_type, parent_group_id=None, node_key=None, sort_order=0):
    """构建模拟的工作流节点对象"""
    node = MagicMock()
    node.node_id = node_id
    node.node_name = node_name
    node.node_type = node_type
    node.node_key = node_key or node_name
    node.parent_group_id = parent_group_id
    node.sort_order = sort_order
    node.del_flag = 0
    return node


def make_mock_role(role_id, role_key, role_name, node_id, workflow_id=1):
    """构建模拟的动态角色对象"""
    role = MagicMock()
    role.role_id = role_id
    role.role_key = role_key
    role.role_name = role_name
    role.node_id = node_id
    role.workflow_id = workflow_id
    role.del_flag = 0
    return role


def make_mock_assignment(assignment_id, entity_type, entity_id, role_key, user_id, user_name):
    """构建模拟的角色分配对象"""
    a = MagicMock()
    a.assignment_id = assignment_id
    a.entity_type = entity_type
    a.entity_id = entity_id
    a.role_key = role_key
    a.user_id = user_id
    a.user_name = user_name
    a.del_flag = 0
    return a


def make_mock_task(task_id, title, requirement_id, workflow_branch_id, assignee_ids=None):
    """构建模拟的任务对象"""
    t = MagicMock()
    t.task_id = task_id
    t.task_code = str(10000000 + task_id)
    t.title = title
    t.requirement_id = requirement_id
    t.workflow_branch_id = workflow_branch_id
    t.assignee_ids = assignee_ids
    t.status = 'Pending'
    t.del_flag = 0
    t.to_dict = MagicMock(return_value={
        'task_id': task_id,
        'title': title,
        'assignee_ids': json.loads(assignee_ids) if assignee_ids else [],
        'workflow_branch_id': workflow_branch_id,
    })
    return t


def make_mock_state(entity_type, entity_id, workflow_id, current_node_id, current_status, current_node_name):
    """构建模拟的实体工作流状态对象"""
    s = MagicMock()
    s.entity_type = entity_type
    s.entity_id = entity_id
    s.workflow_id = workflow_id
    s.current_node_id = current_node_id
    s.current_status = current_status
    s.current_node_name = current_node_name
    s.entered_at = None
    s.to_dict = MagicMock(return_value={
        'entity_type': entity_type,
        'entity_id': entity_id,
        'workflow_id': workflow_id,
        'current_node_id': current_node_id,
        'current_status': current_status,
        'current_node_name': current_node_name,
    })
    return s


# ---------------------------------------------------------------------------
# 测试1: branch_group 节点不参与需求状态流转
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_do_transition_branch_group_does_not_sync_status():
    """
    场景：从 developing（开发中）触发边自动流转到 dev_branch_group（branch_group 类型）
    预期：实体的 current_status 和 current_node_name 保持为"developing"/"开发中"，不被覆盖
    """
    from backend_fastapi.services.workflow_transition_service import WorkflowTransitionService

    svc = WorkflowTransitionService()

    # 状态在 "开发中"(normal) → 触发到 "开发角色配置"(branch_group)
    state = make_mock_state(
        entity_type='requirement', entity_id=10, workflow_id=1,
        current_node_id=5, current_status='developing', current_node_name='开发中'
    )
    target_node = make_mock_node(
        node_id=6, node_name='开发角色配置', node_type='branch_group', node_key='dev_branch_group'
    )
    from_node = make_mock_node(
        node_id=5, node_name='开发中', node_type='normal', node_key='developing'
    )

    db = AsyncMock()
    added_objects = []
    db.add = MagicMock(side_effect=lambda obj: added_objects.append(obj))
    db.commit = AsyncMock()
    db.refresh = AsyncMock()
    db.flush = AsyncMock()

    call_count = [0]
    async def mock_execute(stmt):
        call_count[0] += 1
        idx = call_count[0]
        if idx == 1:
            # 查询 from_node
            return MockScalarResult(from_node)
        else:
            # 后续查询（init_branch_states、_check_trigger_edges 等）返回空
            return MockScalarResult([])
    db.execute = AsyncMock(side_effect=mock_execute)

    # 打桩内部方法
    svc.init_branch_states = AsyncMock(return_value=[])
    svc._create_branch_tasks = AsyncMock(return_value=[])
    svc._get_available_transitions = AsyncMock(return_value=[])
    svc._get_branch_states = AsyncMock(return_value=[])
    svc._sync_entity_status = AsyncMock()
    svc._check_trigger_edges = AsyncMock()

    result = await svc._do_transition(
        db=db, state=state, target_node=target_node,
        trigger_type='auto', operator_id=1, operator_name='系统'
    )

    # 验证：branch_group 不更新 current_status 和 current_node_name
    assert state.current_status == 'developing', \
        f"branch_group 不应改变 current_status，实际={state.current_status}"
    assert state.current_node_name == '开发中', \
        f"branch_group 不应改变 current_node_name，实际={state.current_node_name}"
    # current_node_id 仍然更新（用于内部状态追踪）
    assert state.current_node_id == 6

    # 验证 _sync_entity_status 未被调用（branch_group 不同步主表状态）
    svc._sync_entity_status.assert_not_awaited()
    # 验证 init_branch_states 和 _create_branch_tasks 被调用
    svc.init_branch_states.assert_awaited_once()
    svc._create_branch_tasks.assert_awaited_once()

    print("✓ 测试通过：branch_group 节点不参与需求状态流转")


# ---------------------------------------------------------------------------
# 测试2: branch 子节点的状态不应同步到实体
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_do_transition_branch_does_not_sync_status():
    """
    场景：流转到 branch 类型子节点（如"前端开发"）
    预期：实体的 current_status 和 current_node_name 不变，保持为上级 normal 节点的值
    """
    from backend_fastapi.services.workflow_transition_service import WorkflowTransitionService

    svc = WorkflowTransitionService()

    # 当前状态在 branch_group 内部，但 current_status 仍为上级 normal 节点 "developing"
    state = make_mock_state(
        entity_type='requirement', entity_id=10, workflow_id=1,
        current_node_id=6, current_status='developing', current_node_name='开发中'
    )
    target_node = make_mock_node(
        node_id=7, node_name='前端开发', node_type='branch',
        node_key='branch_frontend', parent_group_id=6
    )
    from_node = make_mock_node(
        node_id=6, node_name='开发角色配置', node_type='branch_group', node_key='dev_branch_group'
    )

    db = AsyncMock()
    db.add = MagicMock()
    db.commit = AsyncMock()
    db.refresh = AsyncMock()

    async def mock_execute(stmt):
        return MockScalarResult(from_node)
    db.execute = AsyncMock(side_effect=mock_execute)

    svc._get_available_transitions = AsyncMock(return_value=[])
    svc._get_branch_states = AsyncMock(return_value=[])
    svc._check_trigger_edges = AsyncMock()

    result = await svc._do_transition(
        db=db, state=state, target_node=target_node,
        trigger_type='auto', operator_name='系统'
    )

    # branch 节点不应改变可见状态，保持为上级 normal 节点值
    assert state.current_status == 'developing', \
        f"branch 节点不应更新 current_status，实际={state.current_status}"
    assert state.current_node_name == '开发中', \
        f"branch 节点不应更新 current_node_name，实际={state.current_node_name}"

    print("✓ 测试通过：branch 子节点不改变可见状态")


# ---------------------------------------------------------------------------
# 测试3: 角色已分配时创建子任务
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_create_branch_tasks_with_assigned_roles():
    """
    场景：流转到分支组时，角色已有人员分配
    预期：为每个分支创建子任务，填充 assignee_ids，并发送通知
    """
    from backend_fastapi.services.workflow_transition_service import WorkflowTransitionService

    svc = WorkflowTransitionService()

    branch_fe = make_mock_node(101, '前端开发', 'branch', parent_group_id=100)
    branch_be = make_mock_node(102, '后端开发', 'branch', parent_group_id=100)
    role_fe = make_mock_role(1, 'dev_fe', '前端开发负责人', node_id=101)
    role_be = make_mock_role(2, 'dev_be', '后端开发负责人', node_id=102)
    assign_fe = make_mock_assignment(1, 'requirement', 10, 'dev_fe', 1001, '张三')
    assign_be = make_mock_assignment(2, 'requirement', 10, 'dev_be', 1002, '李四')

    added_objects = []
    flushed = []
    db = AsyncMock()
    db.add = MagicMock(side_effect=lambda obj: added_objects.append(obj))

    async def mock_flush():
        for obj in added_objects:
            if hasattr(obj, 'task_id') and obj.task_id is None:
                obj.task_id = len(flushed) + 1
                flushed.append(obj)
    db.flush = AsyncMock(side_effect=mock_flush)
    db.commit = AsyncMock()

    call_count = [0]
    async def mock_execute(stmt):
        call_count[0] += 1
        idx = call_count[0]
        if idx == 1: return MockScalarResult([branch_fe, branch_be])  # 分支子节点
        elif idx == 2: return MockScalarResult('10000005')  # 最新 task_code
        elif idx == 3: return MockScalarResult('测试需求A')  # 需求标题
        elif idx == 4: return MockScalarResult(0)  # 分支1无已有子任务
        elif idx == 5: return MockScalarResult(role_fe)  # 分支1角色
        elif idx == 6: return MockScalarResult([assign_fe])  # 分支1角色分配
        elif idx == 7: return MockScalarResult(0)  # 分支2无已有子任务
        elif idx == 8: return MockScalarResult(role_be)  # 分支2角色
        elif idx == 9: return MockScalarResult([assign_be])  # 分支2角色分配
        else: return MockScalarResult(None)
    db.execute = AsyncMock(side_effect=mock_execute)

    result = await svc._create_branch_tasks(
        db=db, entity_type='requirement', entity_id=10,
        branch_group_id=100, operator_name='管理员'
    )

    task_adds = [obj for obj in added_objects if hasattr(obj, 'task_code')]
    notif_adds = [obj for obj in added_objects if hasattr(obj, 'notification_id')]

    assert len(task_adds) == 2, f"应创建2个子任务，实际={len(task_adds)}"
    assert len(notif_adds) == 2, f"应发送2条通知，实际={len(notif_adds)}"

    assert task_adds[0].title == '前端开发'
    assert task_adds[0].workflow_branch_id == 101
    assert task_adds[0].assignee_ids == json.dumps([1001])
    assert task_adds[1].title == '后端开发'
    assert task_adds[1].workflow_branch_id == 102
    assert task_adds[1].assignee_ids == json.dumps([1002])

    assert notif_adds[0].user_id == 1001
    assert '前端开发' in notif_adds[0].content
    assert notif_adds[1].user_id == 1002
    assert '后端开发' in notif_adds[1].content

    print("✓ 测试通过：角色已分配时，创建子任务并发送通知")


# ---------------------------------------------------------------------------
# 测试4: 角色未分配时创建空指派子任务
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_create_branch_tasks_without_assigned_roles():
    """
    场景：流转到分支组时，角色尚未分配人员
    预期：为每个分支创建子任务，assignee_ids 为空，不发送通知
    """
    from backend_fastapi.services.workflow_transition_service import WorkflowTransitionService

    svc = WorkflowTransitionService()
    branch = make_mock_node(201, '前端开发', 'branch', parent_group_id=200)
    role = make_mock_role(1, 'dev_fe', '前端开发负责人', node_id=201)

    added_objects = []
    flushed = []
    db = AsyncMock()
    db.add = MagicMock(side_effect=lambda obj: added_objects.append(obj))
    async def mock_flush():
        for obj in added_objects:
            if hasattr(obj, 'task_id') and obj.task_id is None:
                obj.task_id = len(flushed) + 1
                flushed.append(obj)
    db.flush = AsyncMock(side_effect=mock_flush)
    db.commit = AsyncMock()

    call_count = [0]
    async def mock_execute(stmt):
        call_count[0] += 1
        idx = call_count[0]
        if idx == 1: return MockScalarResult([branch])
        elif idx == 2: return MockScalarResult(None)  # 无 task_code
        elif idx == 3: return MockScalarResult('测试需求B')
        elif idx == 4: return MockScalarResult(0)  # 无已有子任务
        elif idx == 5: return MockScalarResult(role)  # 角色定义
        elif idx == 6: return MockScalarResult([])  # 空分配
        else: return MockScalarResult(None)
    db.execute = AsyncMock(side_effect=mock_execute)

    await svc._create_branch_tasks(
        db=db, entity_type='requirement', entity_id=20,
        branch_group_id=200, operator_name='管理员'
    )

    task_adds = [obj for obj in added_objects if hasattr(obj, 'task_code')]
    notif_adds = [obj for obj in added_objects if hasattr(obj, 'notification_id')]

    assert len(task_adds) == 1, f"应创建1个子任务，实际={len(task_adds)}"
    assert len(notif_adds) == 0, f"不应发送通知，实际={len(notif_adds)}"
    assert task_adds[0].assignee_ids is None

    print("✓ 测试通过：角色未分配时，创建空指派子任务")


# ---------------------------------------------------------------------------
# 测试5: 幂等性 — 已有子任务不重复创建
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_create_branch_tasks_idempotent():
    """
    场景：分支下已有子任务时再次调用
    预期：跳过已有子任务的分支
    """
    from backend_fastapi.services.workflow_transition_service import WorkflowTransitionService

    svc = WorkflowTransitionService()
    branch = make_mock_node(301, '前端开发', 'branch', parent_group_id=300)

    added_objects = []
    db = AsyncMock()
    db.add = MagicMock(side_effect=lambda obj: added_objects.append(obj))
    db.flush = AsyncMock()
    db.commit = AsyncMock()

    call_count = [0]
    async def mock_execute(stmt):
        call_count[0] += 1
        idx = call_count[0]
        if idx == 1: return MockScalarResult([branch])
        elif idx == 2: return MockScalarResult('10000010')
        elif idx == 3: return MockScalarResult('测试需求C')
        elif idx == 4: return MockScalarResult(1)  # 已有1个子任务
        else: return MockScalarResult(None)
    db.execute = AsyncMock(side_effect=mock_execute)

    await svc._create_branch_tasks(
        db=db, entity_type='requirement', entity_id=30,
        branch_group_id=300, operator_name='管理员'
    )

    task_adds = [obj for obj in added_objects if hasattr(obj, 'task_code')]
    assert len(task_adds) == 0, "已有子任务时不应重复创建"

    print("✓ 测试通过：幂等性 — 已有子任务不重复创建")


# ---------------------------------------------------------------------------
# 测试6: 角色变更后同步子任务
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_sync_role_to_branch_tasks():
    """
    场景：角色人员变更后，同步更新关联分支子任务的 assignee_ids
    预期：子任务的 assignee_ids 被更新，新增人员收到通知
    """
    from backend_fastapi.services.workflow_role_service import WorkflowRoleService

    svc = WorkflowRoleService()
    role_def = make_mock_role(1, 'dev_fe', '前端开发负责人', node_id=101)
    existing_task = make_mock_task(
        task_id=50, title='前端开发', requirement_id=10,
        workflow_branch_id=101, assignee_ids=json.dumps([1001])
    )

    added_objects = []
    db = AsyncMock()
    db.add = MagicMock(side_effect=lambda obj: added_objects.append(obj))
    db.commit = AsyncMock()

    call_count = [0]
    async def mock_execute(stmt):
        call_count[0] += 1
        idx = call_count[0]
        if idx == 1: return MockScalarResult(role_def)
        elif idx == 2: return MockScalarResult([existing_task])
        elif idx == 3: return MockScalarResult('测试需求A')
        else: return MockScalarResult(None)
    db.execute = AsyncMock(side_effect=mock_execute)

    await svc._sync_role_to_branch_tasks(
        db=db, entity_type='requirement', entity_id=10,
        role_key='dev_fe', user_ids=[1001, 1003],
        user_names={1001: '张三', 1003: '王五'}
    )

    # 验证 assignee_ids 已更新
    assert existing_task.assignee_ids == json.dumps([1001, 1003])

    # 验证通知：只有1003是新增的
    notif_adds = [obj for obj in added_objects if hasattr(obj, 'notification_id')]
    assert len(notif_adds) == 1, f"应只通知新增人员，实际={len(notif_adds)}"
    assert notif_adds[0].user_id == 1003

    print("✓ 测试通过：角色变更后同步子任务并通知新增人员")


# ---------------------------------------------------------------------------
# 测试7: 角色同步时无关联子任务安全退出
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_sync_role_no_tasks():
    """
    场景：角色变更时该分支下无子任务
    预期：安全退出，不崩溃
    """
    from backend_fastapi.services.workflow_role_service import WorkflowRoleService

    svc = WorkflowRoleService()
    role_def = make_mock_role(1, 'dev_fe', '前端开发负责人', node_id=101)

    db = AsyncMock()
    db.commit = AsyncMock()

    call_count = [0]
    async def mock_execute(stmt):
        call_count[0] += 1
        idx = call_count[0]
        if idx == 1: return MockScalarResult(role_def)
        elif idx == 2: return MockScalarResult([])
        else: return MockScalarResult(None)
    db.execute = AsyncMock(side_effect=mock_execute)

    # 不应抛出异常
    await svc._sync_role_to_branch_tasks(
        db=db, entity_type='requirement', entity_id=10,
        role_key='dev_fe', user_ids=[1001], user_names={1001: '张三'}
    )

    print("✓ 测试通过：无子任务时安全退出")


# ---------------------------------------------------------------------------
# 测试8: _check_trigger_edges 发现 trigger 出边时自动流转
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_check_trigger_edges_auto_transition():
    """
    场景：当前节点有 trigger 类型出边指向分支组
    预期：自动调用 _do_transition 进入目标节点
    """
    from backend_fastapi.services.workflow_transition_service import WorkflowTransitionService

    svc = WorkflowTransitionService()

    state = make_mock_state(
        entity_type='requirement', entity_id=10, workflow_id=1,
        current_node_id=5, current_status='developing', current_node_name='开发中'
    )

    # 模拟 trigger 类型出边
    trigger_edge = MagicMock()
    trigger_edge.target_node_id = 6

    # 模拟目标节点
    target_node = make_mock_node(
        node_id=6, node_name='开发角色配置', node_type='branch_group', node_key='dev_branch_group'
    )

    db = AsyncMock()
    call_count = [0]
    async def mock_execute(stmt):
        call_count[0] += 1
        if call_count[0] == 1:
            # 查询 trigger 出边
            return MockScalarResult(trigger_edge)
        elif call_count[0] == 2:
            # 查询目标节点
            return MockScalarResult(target_node)
        return MockScalarResult(None)
    db.execute = AsyncMock(side_effect=mock_execute)

    # 打桩 _do_transition 以防止真实递归
    svc._do_transition = AsyncMock(return_value={})

    await svc._check_trigger_edges(
        db=db, state=state, operator_id=1, operator_name='系统'
    )

    # 验证 _do_transition 被调用，目标为 trigger 边指向的节点
    svc._do_transition.assert_awaited_once()
    call_args = svc._do_transition.call_args
    assert call_args.kwargs['target_node'] == target_node
    assert call_args.kwargs['trigger_type'] == 'auto'

    print("✓ 测试通过：trigger 出边自动流转到目标节点")


# ---------------------------------------------------------------------------
# 测试9: _check_trigger_edges 无 trigger 出边时安全退出
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_check_trigger_edges_no_trigger():
    """
    场景：当前节点没有 trigger 类型出边
    预期：安全退出，不执行任何流转
    """
    from backend_fastapi.services.workflow_transition_service import WorkflowTransitionService

    svc = WorkflowTransitionService()

    state = make_mock_state(
        entity_type='requirement', entity_id=10, workflow_id=1,
        current_node_id=10, current_status='accepting', current_node_name='待验收'
    )

    db = AsyncMock()
    # 查询 trigger 出边返回 None
    db.execute = AsyncMock(return_value=MockScalarResult(None))

    svc._do_transition = AsyncMock()

    await svc._check_trigger_edges(
        db=db, state=state, operator_id=1, operator_name='系统'
    )

    # 不应调用 _do_transition
    svc._do_transition.assert_not_awaited()

    print("✓ 测试通过：无 trigger 出边时安全退出")


if __name__ == '__main__':
    pytest.main([__file__, '-v', '--tb=short'])
