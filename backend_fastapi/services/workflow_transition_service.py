# -*- coding: utf-8 -*-
"""
工作流流转服务层
负责实体的状态流转、分支执行管理、可用操作查询、流转日志
"""

import json
import logging
from datetime import datetime
from typing import Optional, List

from sqlalchemy import select, update, func, and_, desc
from sqlalchemy.ext.asyncio import AsyncSession

from backend_fastapi.models.workflow_models import (
    WfWorkflowDefinition, WfWorkflowNode, WfWorkflowEdge,
    WfNodeTriggerCondition, WfEntityWorkflowState,
    WfBranchExecutionState, WfWorkflowTransitionLog,
    WfWorkflowDynamicRole, WfEntityRoleAssignment
)
from backend_fastapi.models.pm_models import PMRequirement, PMSubRequirement, PMTask, PMDefect
from backend_fastapi.models.sys_models import SysNotification
from backend_fastapi.models.test_mgt_models import TestCase as TMTestCase

logger = logging.getLogger(__name__)


class WorkflowTransitionService:
    """
    工作流状态流转服务
    提供实体状态初始化、手动/自动流转、分支管理、可用操作查询、流转日志查询
    """

    # ------------------------------------------------------------------
    # 实体工作流状态初始化
    # ------------------------------------------------------------------

    async def init_entity_workflow(
        self,
        db: AsyncSession,
        entity_type: str,
        entity_id: int,
        workflow_id: int,
    ) -> dict:
        """
        为实体初始化工作流状态（创建需求时调用，将实体绑定到起始节点）
        参数：
            db          (AsyncSession) : 异步数据库会话
            entity_type (str)          : 实体类型（如 requirement）
            entity_id   (int)          : 实体ID
            workflow_id (int)          : 工作流ID
        返回：
            dict: 初始化后的实体工作流状态字典
        """
        # 获取工作流定义
        wf_stmt = select(WfWorkflowDefinition).where(
            WfWorkflowDefinition.workflow_id == workflow_id,
            WfWorkflowDefinition.del_flag == 0
        )
        wf = (await db.execute(wf_stmt)).scalar_one_or_none()
        if not wf:
            raise ValueError(f"工作流 ID={workflow_id} 不存在")

        # 查找起始节点
        start_stmt = select(WfWorkflowNode).where(
            WfWorkflowNode.workflow_id == workflow_id,
            WfWorkflowNode.node_type == 'start',
            WfWorkflowNode.del_flag == 0,
        ).limit(1)
        start_node = (await db.execute(start_stmt)).scalar_one_or_none()
        if not start_node:
            raise ValueError(f"工作流 ID={workflow_id} 缺少起始节点")

        # 创建实体工作流状态记录
        state = WfEntityWorkflowState(
            entity_type=entity_type,
            entity_id=entity_id,
            workflow_id=workflow_id,
            workflow_version=wf.version or 1,
            current_node_id=start_node.node_id,
            current_status=start_node.node_key,
            current_node_name=start_node.node_name,
            entered_at=datetime.now(),
        )
        db.add(state)

        # 记录初始化日志
        log = WfWorkflowTransitionLog(
            workflow_id=workflow_id,
            entity_type=entity_type,
            entity_id=entity_id,
            from_node_id=None,
            from_node_name=None,
            from_status=None,
            to_node_id=start_node.node_id,
            to_node_name=start_node.node_name,
            to_status=start_node.node_key,
            trigger_type='system',
            remark='工作流初始化',
        )
        db.add(log)

        await db.commit()
        await db.refresh(state)
        logger.info(f"[工作流流转] 初始化 {entity_type}#{entity_id} → 节点={start_node.node_name}")
        return state.to_dict()

    # ------------------------------------------------------------------
    # 获取实体当前工作流状态
    # ------------------------------------------------------------------

    async def get_entity_state(
        self, db: AsyncSession, entity_type: str, entity_id: int
    ) -> Optional[dict]:
        """
        获取实体当前工作流状态（含可用流转操作和分支状态）
        参数：
            db          (AsyncSession) : 异步数据库会话
            entity_type (str)          : 实体类型
            entity_id   (int)          : 实体ID
        返回：
            dict | None: 实体工作流状态字典
        """
        stmt = select(WfEntityWorkflowState).where(
            WfEntityWorkflowState.entity_type == entity_type,
            WfEntityWorkflowState.entity_id == entity_id,
            WfEntityWorkflowState.del_flag == 0,
        )
        state = (await db.execute(stmt)).scalar_one_or_none()
        if not state:
            return None

        result = state.to_dict()

        # 查询可用流转操作
        result['available_transitions'] = await self._get_available_transitions(
            db, state.workflow_id, state.current_node_id,
            entity_type=state.entity_type, entity_id=state.entity_id
        )

        # 查询分支执行状态
        result['branch_states'] = await self._get_branch_states(
            db, entity_type, entity_id
        )

        return result

    # ------------------------------------------------------------------
    # 手动流转
    # ------------------------------------------------------------------

    async def manual_transition(
        self,
        db: AsyncSession,
        entity_type: str,
        entity_id: int,
        target_node_id: int,
        operator_id: int,
        operator_name: str,
        remark: Optional[str] = None,
        force: bool = False,
    ) -> dict:
        """
        手动流转实体到目标节点
        参数：
            db             (AsyncSession) : 异步数据库会话
            entity_type    (str)          : 实体类型
            entity_id      (int)          : 实体ID
            target_node_id (int)          : 目标节点ID
            operator_id    (int)          : 操作人用户ID
            operator_name  (str)          : 操作人昵称
            remark         (str | None)   : 操作备注
        返回：
            dict: 流转后的实体工作流状态字典
        """
        # 获取当前状态
        state_stmt = select(WfEntityWorkflowState).where(
            WfEntityWorkflowState.entity_type == entity_type,
            WfEntityWorkflowState.entity_id == entity_id,
            WfEntityWorkflowState.del_flag == 0,
        )
        state = (await db.execute(state_stmt)).scalar_one_or_none()
        if not state:
            raise ValueError(f"{entity_type}#{entity_id} 未绑定工作流")

        # 验证目标节点存在
        target_stmt = select(WfWorkflowNode).where(
            WfWorkflowNode.node_id == target_node_id,
            WfWorkflowNode.workflow_id == state.workflow_id,
            WfWorkflowNode.del_flag == 0,
        )
        target_node = (await db.execute(target_stmt)).scalar_one_or_none()
        if not target_node:
            raise ValueError(f"目标节点 ID={target_node_id} 不存在")

        # 验证连线合法性（当前节点 → 目标节点有连线）
        if not force:
            edge_stmt = select(WfWorkflowEdge).where(
                WfWorkflowEdge.workflow_id == state.workflow_id,
                WfWorkflowEdge.source_node_id == state.current_node_id,
                WfWorkflowEdge.target_node_id == target_node_id,
                WfWorkflowEdge.del_flag == 0,
            )
            edge = (await db.execute(edge_stmt)).scalar_one_or_none()
            if not edge:
                raise ValueError(
                    f"不允许从当前节点(ID={state.current_node_id})流转到目标节点(ID={target_node_id})，无有效连线"
                )

        # 执行流转
        return await self._do_transition(
            db=db,
            state=state,
            target_node=target_node,
            trigger_type='manual',
            operator_id=operator_id,
            operator_name=operator_name,
            remark=remark,
        )

    # ------------------------------------------------------------------
    # 分支状态管理
    # ------------------------------------------------------------------

    async def init_branch_states(
        self, db: AsyncSession, entity_type: str, entity_id: int, branch_group_id: int
    ) -> list:
        """
        初始化分支组的所有分支执行状态
        参数：
            db              (AsyncSession) : 异步数据库会话
            entity_type     (str)          : 实体类型
            entity_id       (int)          : 实体ID
            branch_group_id (int)          : 分支组节点ID
        返回：
            list: 分支执行状态字典列表
        """
        # 查询分支组下的所有分支子节点
        branch_stmt = select(WfWorkflowNode).where(
            WfWorkflowNode.parent_group_id == branch_group_id,
            WfWorkflowNode.node_type == 'branch',
            WfWorkflowNode.del_flag == 0,
        ).order_by(WfWorkflowNode.sort_order)
        branches = (await db.execute(branch_stmt)).scalars().all()

        results = []
        for branch in branches:
            exec_state = WfBranchExecutionState(
                entity_type=entity_type,
                entity_id=entity_id,
                branch_group_id=branch_group_id,
                branch_node_id=branch.node_id,
                branch_status='pending',
            )
            db.add(exec_state)
            await db.flush()
            results.append(exec_state.to_dict())

        await db.commit()
        logger.info(f"[工作流流转] 初始化分支组 {branch_group_id} 的 {len(results)} 个分支状态")
        return results

    async def update_branch_status(
        self,
        db: AsyncSession,
        entity_type: str,
        entity_id: int,
        branch_node_id: int,
        branch_status: str,
    ) -> Optional[dict]:
        """
        更新指定分支的执行状态
        参数：
            db              (AsyncSession) : 异步数据库会话
            entity_type     (str)          : 实体类型
            entity_id       (int)          : 实体ID
            branch_node_id  (int)          : 分支子节点ID
            branch_status   (str)          : 新状态：in_progress/completed/skipped
        返回：
            dict | None: 更新后的分支执行状态
        """
        stmt = select(WfBranchExecutionState).where(
            WfBranchExecutionState.entity_type == entity_type,
            WfBranchExecutionState.entity_id == entity_id,
            WfBranchExecutionState.branch_node_id == branch_node_id,
            WfBranchExecutionState.del_flag == 0,
        )
        exec_state = (await db.execute(stmt)).scalar_one_or_none()
        if not exec_state:
            return None

        now = datetime.now()
        exec_state.branch_status = branch_status
        if branch_status == 'in_progress' and not exec_state.started_at:
            exec_state.started_at = now
        if branch_status in ('completed', 'skipped'):
            exec_state.completed_at = now

        await db.commit()
        await db.refresh(exec_state)

        # 检查是否满足分支组汇聚条件
        await self._check_branch_group_convergence(
            db, entity_type, entity_id, exec_state.branch_group_id
        )

        return exec_state.to_dict()

    # ------------------------------------------------------------------
    # 流转日志查询
    # ------------------------------------------------------------------

    async def get_transition_logs(
        self,
        db: AsyncSession,
        entity_type: str,
        entity_id: int,
        page: int = 1,
        page_size: int = 50,
    ) -> dict:
        """
        获取实体的流转日志列表
        参数：
            db          (AsyncSession) : 异步数据库会话
            entity_type (str)          : 实体类型
            entity_id   (int)          : 实体ID
            page        (int)          : 页码
            page_size   (int)          : 每页条数
        返回：
            dict: { total, list } 分页结果
        """
        conditions = [
            WfWorkflowTransitionLog.entity_type == entity_type,
            WfWorkflowTransitionLog.entity_id == entity_id,
        ]

        count_stmt = select(func.count()).select_from(WfWorkflowTransitionLog).where(*conditions)
        total = (await db.execute(count_stmt)).scalar() or 0

        stmt = (
            select(WfWorkflowTransitionLog)
            .where(*conditions)
            .order_by(WfWorkflowTransitionLog.create_time.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        logs = (await db.execute(stmt)).scalars().all()

        return {
            'total': total,
            'list': [log.to_dict() for log in logs],
        }

    # ------------------------------------------------------------------
    # 私有辅助方法
    # ------------------------------------------------------------------

    async def _do_transition(
        self,
        db: AsyncSession,
        state: WfEntityWorkflowState,
        target_node: WfWorkflowNode,
        trigger_type: str,
        operator_id: Optional[int] = None,
        operator_name: Optional[str] = None,
        remark: Optional[str] = None,
    ) -> dict:
        """
        执行实际的状态流转逻辑（内部方法）
        参数：
            db            (AsyncSession)         : 异步数据库会话
            state         (WfEntityWorkflowState): 当前状态实体
            target_node   (WfWorkflowNode)       : 目标节点实体
            trigger_type  (str)                   : 触发类型
            operator_id   (int | None)            : 操作人ID
            operator_name (str | None)            : 操作人昵称
            remark        (str | None)            : 备注
        返回：
            dict: 流转后的实体工作流状态字典
        """
        now = datetime.now()

        # 获取当前节点名称快照
        from_node_stmt = select(WfWorkflowNode).where(
            WfWorkflowNode.node_id == state.current_node_id,
            WfWorkflowNode.del_flag == 0,
        )
        from_node = (await db.execute(from_node_stmt)).scalar_one_or_none()

        # 记录流转日志
        log = WfWorkflowTransitionLog(
            workflow_id=state.workflow_id,
            entity_type=state.entity_type,
            entity_id=state.entity_id,
            from_node_id=state.current_node_id,
            from_node_name=from_node.node_name if from_node else None,
            from_status=state.current_status,
            to_node_id=target_node.node_id,
            to_node_name=target_node.node_name,
            to_status=target_node.node_key,
            trigger_type=trigger_type,
            operator_id=operator_id,
            operator_name=operator_name,
            remark=remark,
        )
        db.add(log)

        # 更新实体工作流状态
        state.current_node_id = target_node.node_id
        # branch_group 节点：若 node_config 配置了 display_status，则将其作为实体的可见状态
        # branch / branch_group（无 display_status）节点不影响实体的业务状态
        branch_display_status = None
        if target_node.node_type not in ('branch_group', 'branch'):
            state.current_status = target_node.node_key
            state.current_node_name = target_node.node_name
        elif target_node.node_type == 'branch_group':
            node_cfg = target_node.node_config or {}
            branch_display_status = node_cfg.get('display_status')
            if branch_display_status:
                # branch_group 配置了可见状态（如 test_branch_group → testing），更新实体状态
                state.current_status = branch_display_status
                state.current_node_name = target_node.node_name
        state.entered_at = now

        await db.commit()
        await db.refresh(state)

        logger.info(
            f"[工作流流转] {state.entity_type}#{state.entity_id} "
            f"从[{from_node.node_name if from_node else '无'}]→[{target_node.node_name}] "
            f"触发类型={trigger_type}"
            + (f"，实体状态→{branch_display_status}" if branch_display_status else "")
        )

        # 同步实体主表状态（工作流状态 → 业务实体表 status 字段）
        if target_node.node_type not in ('branch_group', 'branch'):
            await self._sync_entity_status(
                db, state.entity_type, state.entity_id, target_node.node_key
            )
        elif branch_display_status:
            # branch_group 配置了 display_status，同步更新主表状态
            await self._sync_entity_status(
                db, state.entity_type, state.entity_id, branch_display_status
            )

        # 如果目标节点是分支组，自动初始化分支状态并创建子任务
        if target_node.node_type == 'branch_group':
            await self.init_branch_states(
                db, state.entity_type, state.entity_id, target_node.node_id
            )
            # 为每个分支自动创建子任务，已有角色分配则同步指派并通知
            await self._create_branch_tasks(
                db, state.entity_type, state.entity_id, target_node.node_id,
                operator_name=operator_name,
            )

        # 检查是否存在 trigger 类型出边，自动继续流转（如"开发中"→角色配置分支组）
        await self._check_trigger_edges(
            db, state, operator_id=operator_id, operator_name=operator_name
        )

        # 构造返回数据
        result = state.to_dict()
        result['available_transitions'] = await self._get_available_transitions(
            db, state.workflow_id, state.current_node_id,
            entity_type=state.entity_type, entity_id=state.entity_id
        )
        result['branch_states'] = await self._get_branch_states(
            db, state.entity_type, state.entity_id
        )
        return result

    async def _check_trigger_edges(
        self,
        db: AsyncSession,
        state: WfEntityWorkflowState,
        operator_id: Optional[int] = None,
        operator_name: Optional[str] = None,
    ) -> None:
        """
        检查当前节点是否有 trigger 类型出边，有则自动继续流转。
        用于"开发中"等普通节点自动进入后续的角色配置分支组。
        参数：
            db            (AsyncSession)         : 异步数据库会话
            state         (WfEntityWorkflowState): 当前实体工作流状态
            operator_id   (int | None)            : 操作人ID
            operator_name (str | None)            : 操作人昵称
        返回：
            None
        """
        trigger_edge_stmt = (
            select(WfWorkflowEdge)
            .where(
                WfWorkflowEdge.workflow_id == state.workflow_id,
                WfWorkflowEdge.source_node_id == state.current_node_id,
                WfWorkflowEdge.edge_type == 'trigger',
                WfWorkflowEdge.del_flag == 0,
            )
            .limit(1)
        )
        trigger_edge = (await db.execute(trigger_edge_stmt)).scalar_one_or_none()
        if not trigger_edge:
            logger.info(
                f"[工作流流转] {state.entity_type}#{state.entity_id} "
                f"当前节点ID={state.current_node_id} 无 trigger 类型出边，不自动流转"
            )
            return

        # 查找目标节点
        target_stmt = select(WfWorkflowNode).where(
            WfWorkflowNode.node_id == trigger_edge.target_node_id,
            WfWorkflowNode.del_flag == 0,
        )
        target_node = (await db.execute(target_stmt)).scalar_one_or_none()
        if not target_node:
            logger.warning(
                f"[工作流流转] trigger 边目标节点 {trigger_edge.target_node_id} 不存在"
            )
            return

        logger.info(
            f"[工作流流转] 检测到 trigger 出边，自动流转: "
            f"{state.entity_type}#{state.entity_id} → {target_node.node_name}"
        )
        await self._do_transition(
            db=db,
            state=state,
            target_node=target_node,
            trigger_type='auto',
            operator_id=operator_id,
            operator_name=operator_name,
            remark='触发边自动流转',
        )

    async def _get_available_transitions(
        self,
        db: AsyncSession,
        workflow_id: int,
        current_node_id: int,
        entity_type: Optional[str] = None,
        entity_id: Optional[int] = None,
    ) -> list:
        """
        获取当前节点可用的流转操作列表（含软提示信息）
        参数：
            db              (AsyncSession) : 异步数据库会话
            workflow_id     (int)          : 工作流ID
            current_node_id (int)          : 当前节点ID
            entity_type     (str | None)   : 实体类型（用于生成软提示）
            entity_id       (int | None)   : 实体ID（用于生成软提示）
        返回：
            list: 可流转的目标节点信息列表
        """
        # 查询从当前节点出发的所有连线
        edge_stmt = (
            select(WfWorkflowEdge)
            .where(
                WfWorkflowEdge.workflow_id == workflow_id,
                WfWorkflowEdge.source_node_id == current_node_id,
                WfWorkflowEdge.del_flag == 0,
            )
            .order_by(WfWorkflowEdge.sort_order)
        )
        edges = (await db.execute(edge_stmt)).scalars().all()

        transitions = []
        for edge in edges:
            # 只返回用户可操作的边类型（normal=正向流转, reject=回退）
            # trigger/branch_in/branch_out 由系统内部自动处理，不展示为用户按钮
            if edge.edge_type in ('trigger', 'branch_in', 'branch_out'):
                continue

            # 查目标节点信息
            node_stmt = select(WfWorkflowNode).where(
                WfWorkflowNode.node_id == edge.target_node_id,
                WfWorkflowNode.del_flag == 0,
            )
            target_node = (await db.execute(node_stmt)).scalar_one_or_none()
            if target_node:
                transition_item = {
                    'edge_id': edge.edge_id,
                    'target_node_id': target_node.node_id,
                    'target_node_key': target_node.node_key,
                    'target_node_name': target_node.node_name,
                    'target_node_type': target_node.node_type,
                    'edge_label': edge.edge_label,
                    'edge_type': edge.edge_type,
                    'hint': None,
                    'hint_level': None,
                }
                transitions.append(transition_item)

        # 生成软提示信息（如未通过的测试用例数量）
        if entity_type and entity_id and transitions:
            await self._fill_transition_hints(
                db, transitions, entity_type, entity_id, current_node_id, workflow_id
            )

        return transitions

    async def _get_branch_states(
        self, db: AsyncSession, entity_type: str, entity_id: int
    ) -> list:
        """
        获取实体的所有分支执行状态
        参数：
            db          (AsyncSession) : 异步数据库会话
            entity_type (str)          : 实体类型
            entity_id   (int)          : 实体ID
        返回：
            list: 分支执行状态字典列表
        """
        stmt = (
            select(WfBranchExecutionState)
            .where(
                WfBranchExecutionState.entity_type == entity_type,
                WfBranchExecutionState.entity_id == entity_id,
                WfBranchExecutionState.del_flag == 0,
            )
        )
        results = (await db.execute(stmt)).scalars().all()

        branch_list = []
        for bs in results:
            d = bs.to_dict()
            # 补充分支节点名称
            node_stmt = select(WfWorkflowNode).where(
                WfWorkflowNode.node_id == bs.branch_node_id,
                WfWorkflowNode.del_flag == 0,
            )
            node = (await db.execute(node_stmt)).scalar_one_or_none()
            d['branch_node_name'] = node.node_name if node else None
            d['branch_node_key'] = node.node_key if node else None
            branch_list.append(d)

        return branch_list

    async def _check_branch_group_convergence(
        self,
        db: AsyncSession,
        entity_type: str,
        entity_id: int,
        branch_group_id: int,
    ) -> None:
        """
        检查分支组是否满足汇聚条件，满足则自动触发流转
        参数：
            db              (AsyncSession) : 异步数据库会话
            entity_type     (str)          : 实体类型
            entity_id       (int)          : 实体ID
            branch_group_id (int)          : 分支组节点ID
        返回：
            None
        """
        # 查询该分支组所有分支状态
        stmt = select(WfBranchExecutionState).where(
            WfBranchExecutionState.entity_type == entity_type,
            WfBranchExecutionState.entity_id == entity_id,
            WfBranchExecutionState.branch_group_id == branch_group_id,
            WfBranchExecutionState.del_flag == 0,
        )
        all_branches = (await db.execute(stmt)).scalars().all()
        if not all_branches:
            return

        # 检查是否所有分支都已完成或跳过
        all_done = all(b.branch_status in ('completed', 'skipped') for b in all_branches)
        if not all_done:
            return

        # 获取当前实体状态，确认实体确实在这个分支组
        state_stmt = select(WfEntityWorkflowState).where(
            WfEntityWorkflowState.entity_type == entity_type,
            WfEntityWorkflowState.entity_id == entity_id,
            WfEntityWorkflowState.current_node_id == branch_group_id,
            WfEntityWorkflowState.del_flag == 0,
        )
        state = (await db.execute(state_stmt)).scalar_one_or_none()
        if not state:
            return

        # 查找分支组节点对应的触发条件
        cond_stmt = select(WfNodeTriggerCondition).where(
            WfNodeTriggerCondition.node_id == branch_group_id,
            WfNodeTriggerCondition.condition_type == 'all_branches_done',
            WfNodeTriggerCondition.del_flag == 0,
        )
        cond = (await db.execute(cond_stmt)).scalar_one_or_none()

        # 查找分支汇出连线（从分支节点到下一节点的 branch_out 类型连线）
        branch_node_ids = [b.branch_node_id for b in all_branches]
        if branch_node_ids:
            out_edge_stmt = select(WfWorkflowEdge).where(
                WfWorkflowEdge.source_node_id.in_(branch_node_ids),
                WfWorkflowEdge.edge_type == 'branch_out',
                WfWorkflowEdge.del_flag == 0,
            ).limit(1)
            out_edge = (await db.execute(out_edge_stmt)).scalar_one_or_none()
        else:
            out_edge = None

        # 确定目标节点
        target_node_id = None
        if cond and cond.target_node_id:
            target_node_id = cond.target_node_id
        elif out_edge:
            target_node_id = out_edge.target_node_id

        if not target_node_id:
            logger.warning(f"[工作流流转] 分支组 {branch_group_id} 所有分支已完成，但找不到汇出目标节点")
            return

        # 检查是否自动流转
        auto = True
        if cond and cond.auto_transition == 0:
            auto = False

        if auto:
            target_stmt = select(WfWorkflowNode).where(
                WfWorkflowNode.node_id == target_node_id,
                WfWorkflowNode.del_flag == 0,
            )
            target_node = (await db.execute(target_stmt)).scalar_one_or_none()
            if target_node:
                await self._do_transition(
                    db=db,
                    state=state,
                    target_node=target_node,
                    trigger_type='auto',
                    remark='分支组全部完成，自动汇聚流转',
                )
                logger.info(
                    f"[工作流流转] 分支组汇聚自动流转: {entity_type}#{entity_id} → {target_node.node_name}"
                )

    # ------------------------------------------------------------------
    # 子项状态触发条件检查（all_children_status）
    # ------------------------------------------------------------------

    async def check_children_status_trigger(
        self,
        db: AsyncSession,
        entity_type: str,
        entity_id: int,
    ) -> Optional[dict]:
        """
        检查实体当前节点是否配置了 all_children_status 触发条件，
        若满足则执行自动/高亮流转。
        通常在子需求状态变更、任务完成、测试用例通过时调用。
        参数：
            db          (AsyncSession) : 异步数据库会话
            entity_type (str)          : 实体类型（如 requirement）
            entity_id   (int)          : 实体ID（如 req_id）
        返回：
            dict | None: 流转后的状态（自动流转时），否则返回 None
        """
        # 获取当前实体工作流状态
        state_stmt = select(WfEntityWorkflowState).where(
            WfEntityWorkflowState.entity_type == entity_type,
            WfEntityWorkflowState.entity_id == entity_id,
            WfEntityWorkflowState.del_flag == 0,
        )
        state = (await db.execute(state_stmt)).scalar_one_or_none()
        if not state:
            return None

        # 查询当前节点的 all_children_status 类型触发条件
        cond_stmt = select(WfNodeTriggerCondition).where(
            WfNodeTriggerCondition.node_id == state.current_node_id,
            WfNodeTriggerCondition.workflow_id == state.workflow_id,
            WfNodeTriggerCondition.condition_type == 'all_children_status',
            WfNodeTriggerCondition.del_flag == 0,
        )
        conditions = (await db.execute(cond_stmt)).scalars().all()
        if not conditions:
            return None

        # 逐条检查触发条件
        for cond in conditions:
            satisfied = await self._evaluate_children_status(
                db, entity_type, entity_id, cond.condition_config
            )
            if not satisfied:
                continue

            # 条件满足，确定目标节点
            target_node_id = cond.target_node_id
            if not target_node_id:
                # 未配置目标节点时沿普通连线查找
                edge_stmt = select(WfWorkflowEdge).where(
                    WfWorkflowEdge.workflow_id == state.workflow_id,
                    WfWorkflowEdge.source_node_id == state.current_node_id,
                    WfWorkflowEdge.edge_type.in_(['normal', 'trigger']),
                    WfWorkflowEdge.del_flag == 0,
                ).limit(1)
                edge = (await db.execute(edge_stmt)).scalar_one_or_none()
                if edge:
                    target_node_id = edge.target_node_id

            if not target_node_id:
                logger.warning(
                    f"[工作流流转] all_children_status 条件满足但无目标节点: "
                    f"{entity_type}#{entity_id}, 节点ID={state.current_node_id}"
                )
                continue

            # 判断是否自动流转
            if cond.auto_transition == 0:
                logger.info(
                    f"[工作流流转] all_children_status 条件满足(仅高亮): "
                    f"{entity_type}#{entity_id}, 目标节点ID={target_node_id}"
                )
                continue

            # 执行自动流转
            target_stmt = select(WfWorkflowNode).where(
                WfWorkflowNode.node_id == target_node_id,
                WfWorkflowNode.del_flag == 0,
            )
            target_node = (await db.execute(target_stmt)).scalar_one_or_none()
            if not target_node:
                continue

            result = await self._do_transition(
                db=db,
                state=state,
                target_node=target_node,
                trigger_type='auto',
                remark='子项状态全部满足条件，自动流转',
            )
            logger.info(
                f"[工作流流转] all_children_status 自动流转: "
                f"{entity_type}#{entity_id} → {target_node.node_name}"
            )
            return result

        return None

    async def try_advance_to_testing(
        self,
        db: AsyncSession,
        entity_type: str,
        entity_id: int,
        operator_id: Optional[int] = None,
        operator_name: Optional[str] = None,
    ) -> None:
        """
        当子任务（测试任务）首次启动时，检查父实体是否仍处于"待测试"阶段。
        若父实体的 current_status == pending_test，则：
          1. 尝试触发 pending_test → test_branch_group 的 trigger 边（若尚未流转）
          2. 若工作流中不存在 trigger 边，则直接将父实体状态更新为 testing（测试中）
        保证"测试人员任务变为进行中"时父需求同步流转到"测试中"状态。
        参数：
            db            (AsyncSession) : 异步数据库会话
            entity_type   (str)          : 父实体类型（如 requirement）
            entity_id     (int)          : 父实体ID
            operator_id   (int | None)   : 操作人ID
            operator_name (str | None)   : 操作人名称
        返回：
            None
        """
        try:
            # 查询父实体当前工作流状态
            state_stmt = select(WfEntityWorkflowState).where(
                WfEntityWorkflowState.entity_type == entity_type,
                WfEntityWorkflowState.entity_id == entity_id,
                WfEntityWorkflowState.del_flag == 0,
            )
            state = (await db.execute(state_stmt)).scalar_one_or_none()
            if not state or state.current_status != 'pending_test':
                return

            # 检查当前节点是否已在 test_branch_group（node key）
            current_node_stmt = select(WfWorkflowNode).where(
                WfWorkflowNode.node_id == state.current_node_id,
                WfWorkflowNode.del_flag == 0,
            )
            current_node = (await db.execute(current_node_stmt)).scalar_one_or_none()
            if current_node and current_node.node_key == 'test_branch_group':
                # 已在 test_branch_group，直接将实体状态更新为 testing
                await self._sync_entity_status(db, entity_type, entity_id, 'testing')
                state.current_status = 'testing'
                await db.commit()
                logger.info(f"[测试启动] {entity_type}#{entity_id} 已在测试分支组，直接更新状态为 testing")
                return

            # 优先尝试触发 pending_test → test_branch_group 的 trigger 边
            trigger_edge_stmt = select(WfWorkflowEdge).where(
                WfWorkflowEdge.workflow_id == state.workflow_id,
                WfWorkflowEdge.source_node_id == state.current_node_id,
                WfWorkflowEdge.edge_type == 'trigger',
                WfWorkflowEdge.del_flag == 0,
            ).limit(1)
            trigger_edge = (await db.execute(trigger_edge_stmt)).scalar_one_or_none()

            if trigger_edge:
                # 触发边存在，走正常流转逻辑（会触发 init_branch_states + _create_branch_tasks）
                await self._check_trigger_edges(
                    db, state, operator_id=operator_id, operator_name=operator_name
                )
                logger.info(f"[测试启动] {entity_type}#{entity_id} 触发 pending_test→test_branch_group 流转")
                return

            # 若没有 trigger 边（旧版工作流实例），查找 test_branch_group 节点直接流转
            test_group_stmt = select(WfWorkflowNode).where(
                WfWorkflowNode.workflow_id == state.workflow_id,
                WfWorkflowNode.node_key == 'test_branch_group',
                WfWorkflowNode.del_flag == 0,
            )
            test_group_node = (await db.execute(test_group_stmt)).scalar_one_or_none()

            if test_group_node:
                await self._do_transition(
                    db=db,
                    state=state,
                    target_node=test_group_node,
                    trigger_type='auto',
                    operator_id=operator_id,
                    operator_name=operator_name,
                    remark='测试任务启动，自动进入测试角色配置阶段',
                )
                logger.info(f"[测试启动] {entity_type}#{entity_id} 直接流转到 test_branch_group")
            else:
                # 工作流中无 test_branch_group 节点（自定义工作流），直接更新实体状态
                await self._sync_entity_status(db, entity_type, entity_id, 'testing')
                state.current_status = 'testing'
                await db.commit()
                logger.info(f"[测试启动] {entity_type}#{entity_id} 无 test_branch_group，直接更新状态为 testing")
        except Exception as e:
            logger.error(
                f"[测试启动] {entity_type}#{entity_id} 自动推进异常: {e}",
                exc_info=True,
            )

    async def _evaluate_children_status(
        self,
        db: AsyncSession,
        entity_type: str,
        entity_id: int,
        config: dict,
    ) -> bool:
        """
        评估子项状态是否满足条件配置
        参数：
            db          (AsyncSession) : 异步数据库会话
            entity_type (str)          : 实体类型
            entity_id   (int)          : 实体ID
            config      (dict)         : 条件配置，包含 child_types、required_status、match_mode
        返回：
            bool: 是否满足条件
        """
        child_types = config.get('child_types', [])
        required_status = config.get('required_status', 'completed')
        match_mode = config.get('match_mode', 'all')

        # 兼容 required_status 为字符串或列表
        if isinstance(required_status, str):
            required_status_set = {required_status}
        else:
            required_status_set = set(required_status)

        if not child_types:
            return False

        # 存放各类子项的（总数, 满足数）
        check_results = []

        for child_type in child_types:
            total, matched = await self._count_children_by_type(
                db, entity_type, entity_id, child_type, required_status_set
            )
            if total == 0:
                # 该类子项不存在，跳过（不阻塞条件判断）
                continue
            check_results.append((total, matched))

        if not check_results:
            # 所有类型都无子项，条件不满足
            return False

        if match_mode == 'all':
            # 所有子项都必须满足
            return all(total == matched for total, matched in check_results)
        elif match_mode == 'any':
            # 任一类型的子项全部满足即可
            return any(total == matched for total, matched in check_results)
        else:
            return False

    async def _count_children_by_type(
        self,
        db: AsyncSession,
        entity_type: str,
        entity_id: int,
        child_type: str,
        required_status_set: set,
    ) -> tuple:
        """
        按子项类型统计总数和满足状态的数量
        参数：
            db                  (AsyncSession) : 异步数据库会话
            entity_type         (str)          : 实体类型
            entity_id           (int)          : 实体ID
            child_type          (str)          : 子项类型（sub_requirement/task/test_case）
            required_status_set (set)          : 要求的状态集合
        返回：
            tuple: (总数, 满足条件的数量)
        """
        if child_type == 'sub_requirement':
            return await self._count_sub_requirements(
                db, entity_type, entity_id, required_status_set
            )
        elif child_type == 'task':
            return await self._count_tasks(
                db, entity_type, entity_id, required_status_set
            )
        elif child_type == 'test_case':
            return await self._count_test_cases(
                db, entity_type, entity_id, required_status_set
            )
        else:
            logger.warning(f"[工作流流转] 未知的子项类型: {child_type}")
            return (0, 0)

    async def _count_sub_requirements(
        self,
        db: AsyncSession,
        entity_type: str,
        entity_id: int,
        required_status_set: set,
    ) -> tuple:
        """
        统计子需求总数和满足状态的数量
        参数：
            db                  (AsyncSession) : 异步数据库会话
            entity_type         (str)          : 实体类型
            entity_id           (int)          : 实体ID（需求ID）
            required_status_set (set)          : 要求的状态集合
        返回：
            tuple: (总数, 满足条件的数量)
        """
        # 查询该需求下所有未删除的子需求
        total_stmt = select(func.count()).select_from(PMSubRequirement).where(
            PMSubRequirement.requirement_id == entity_id,
            PMSubRequirement.del_flag == 0,
        )
        total = (await db.execute(total_stmt)).scalar() or 0

        if total == 0:
            return (0, 0)

        # 统计状态满足条件的子需求数量
        matched_stmt = select(func.count()).select_from(PMSubRequirement).where(
            PMSubRequirement.requirement_id == entity_id,
            PMSubRequirement.del_flag == 0,
            PMSubRequirement.status.in_(required_status_set),
        )
        matched = (await db.execute(matched_stmt)).scalar() or 0

        return (total, matched)

    async def _count_tasks(
        self,
        db: AsyncSession,
        entity_type: str,
        entity_id: int,
        required_status_set: set,
    ) -> tuple:
        """
        统计任务总数和满足状态的数量
        参数：
            db                  (AsyncSession) : 异步数据库会话
            entity_type         (str)          : 实体类型
            entity_id           (int)          : 实体ID（需求ID）
            required_status_set (set)          : 要求的状态集合
        返回：
            tuple: (总数, 满足条件的数量)
        """
        # 查询该需求下所有未删除的任务
        total_stmt = select(func.count()).select_from(PMTask).where(
            PMTask.requirement_id == entity_id,
            PMTask.del_flag == 0,
        )
        total = (await db.execute(total_stmt)).scalar() or 0

        if total == 0:
            return (0, 0)

        matched_stmt = select(func.count()).select_from(PMTask).where(
            PMTask.requirement_id == entity_id,
            PMTask.del_flag == 0,
            PMTask.status.in_(required_status_set),
        )
        matched = (await db.execute(matched_stmt)).scalar() or 0

        return (total, matched)

    async def _count_test_cases(
        self,
        db: AsyncSession,
        entity_type: str,
        entity_id: int,
        required_status_set: set,
    ) -> tuple:
        """
        统计测试用例总数和满足状态的数量
        测试用例的 case_status 为整数：0=未执行, 1=通过, 2=阻塞, 3=失败, 4=遗留
        需要将文本状态映射到整数进行比较
        参数：
            db                  (AsyncSession) : 异步数据库会话
            entity_type         (str)          : 实体类型
            entity_id           (int)          : 实体ID（需求ID）
            required_status_set (set)          : 要求的状态集合（文本或数字）
        返回：
            tuple: (总数, 满足条件的数量)
        """
        # 文本状态到整数的映射
        status_text_to_int = {
            'passed': 1, 'completed': 1,  # completed 视为通过
            'blocked': 2,
            'failed': 3,
        }

        # 将文本状态转为整数集合
        int_status_set = set()
        for s in required_status_set:
            if isinstance(s, int):
                int_status_set.add(s)
            elif s in status_text_to_int:
                int_status_set.add(status_text_to_int[s])

        if not int_status_set:
            # 默认视为要求通过
            int_status_set = {1}

        # 查询该需求下所有测试用例
        total_stmt = select(func.count()).select_from(TMTestCase).where(
            TMTestCase.req_id == entity_id,
            TMTestCase.del_flag == 0,
        )
        total = (await db.execute(total_stmt)).scalar() or 0

        if total == 0:
            return (0, 0)

        matched_stmt = select(func.count()).select_from(TMTestCase).where(
            TMTestCase.req_id == entity_id,
            TMTestCase.del_flag == 0,
            TMTestCase.case_status.in_(int_status_set),
        )
        matched = (await db.execute(matched_stmt)).scalar() or 0

        return (total, matched)

    # ------------------------------------------------------------------
    # 实体状态双向同步
    # ------------------------------------------------------------------

    async def _sync_entity_status(
        self,
        db: AsyncSession,
        entity_type: str,
        entity_id: int,
        new_status: str,
    ) -> None:
        """
        将工作流节点状态同步到实体主表的 status 字段，同时处理 started_at / completed_at 的自动记录。
        流转成功后自动调用，确保 pm_requirement.status 等与工作流状态一致。
        参数：
            db          (AsyncSession) : 异步数据库会话
            entity_type (str)          : 实体类型（requirement/sub_requirement/task/defect）
            entity_id   (int)          : 实体ID
            new_status  (str)          : 新状态值（对应节点的 node_key）
        返回：
            None
        """
        # 实体类型 → (模型类, 主键字段名) 映射
        model_map = {
            'requirement': (PMRequirement, 'req_id'),
            'sub_requirement': (PMSubRequirement, 'sub_req_id'),
            'task': (PMTask, 'task_id'),
            'defect': (PMDefect, 'defect_id'),
        }

        if entity_type not in model_map:
            logger.warning(f"[状态同步] 未知实体类型 {entity_type}，跳过状态同步")
            return

        model_cls, pk_field = model_map[entity_type]

        # 各实体类型定义"尚未正式启动"的状态集合：流出这些状态时才首次记录 started_at
        # requirement: draft（草稿）、pending（待内审）都是启动前状态
        # sub_requirement / task: not_started 是起始状态
        # defect: 没有 started_at 字段，传空集合跳过
        pre_start_map = {
            'requirement':     {'draft', 'pending'},
            'sub_requirement': {'not_started'},
            'task':            {'not_started'},
            'defect':          set(),
        }

        # 各实体类型定义"已完成"状态集合：进入时记录 completed_at，离开时清除
        completed_status_map = {
            'requirement':     {'completed'},
            'sub_requirement': {'online', 'completed'},
            'task':            {'completed'},
            'defect':          {'closed', 'resolved'},
        }

        pre_start_statuses = pre_start_map.get(entity_type, set())
        completed_statuses = completed_status_map.get(entity_type, set())

        # 判断实体是否有 started_at / completed_at 字段
        has_started_at  = hasattr(model_cls, 'started_at')
        has_completed_at = hasattr(model_cls, 'completed_at')

        try:
            # 先查出当前实体，以便比对旧状态
            select_stmt = select(model_cls).where(getattr(model_cls, pk_field) == entity_id)
            entity = (await db.execute(select_stmt)).scalar_one_or_none()
            if entity is None:
                logger.warning(f"[状态同步] {entity_type}#{entity_id} 记录不存在，跳过")
                return

            old_status = entity.status
            update_values = {'status': new_status}
            now = datetime.now()

            # ── started_at 自动记录逻辑 ──
            # 条件：①实体有该字段 ②之前处于"未启动"状态 ③新状态已不在"未启动"集合 ④当前 started_at 尚未记录
            if (
                has_started_at
                and pre_start_statuses
                and old_status in pre_start_statuses
                and new_status not in pre_start_statuses
                and not entity.started_at
            ):
                update_values['started_at'] = now
                logger.info(
                    f"[状态同步] {entity_type}#{entity_id} 首次启动，记录 started_at={now}"
                )
            # 若回退至"未启动"状态，则清除 started_at
            elif has_started_at and pre_start_statuses and new_status in pre_start_statuses:
                update_values['started_at'] = None

            # ── completed_at 自动记录逻辑 ──
            if has_completed_at:
                if new_status in completed_statuses:
                    update_values['completed_at'] = now
                elif old_status in completed_statuses and new_status not in completed_statuses:
                    # 从已完成状态回退，清除完成时间
                    update_values['completed_at'] = None

            stmt = (
                update(model_cls)
                .where(getattr(model_cls, pk_field) == entity_id)
                .values(**update_values)
            )
            await db.execute(stmt)
            await db.commit()
            logger.info(
                f"[状态同步] {entity_type}#{entity_id} 实体表 status 已同步为 '{new_status}'"
                + (f"，started_at={update_values['started_at']}" if 'started_at' in update_values else "")
            )
        except Exception as e:
            logger.error(
                f"[状态同步] {entity_type}#{entity_id} 同步失败: {e}",
                exc_info=True,
            )
            # 同步失败不阻塞流转操作，但必须回滚以恢复会话可用状态
            try:
                await db.rollback()
            except Exception:
                pass

    # ------------------------------------------------------------------
    # 分支子任务自动完成检查
    # ------------------------------------------------------------------

    async def check_branch_tasks_completion(
        self,
        db: AsyncSession,
        entity_type: str,
        entity_id: int,
        branch_node_id: int,
    ) -> None:
        """
        检查某分支下所有子任务和子需求是否全部完成，
        若全部完成则自动将分支状态标记为 completed。
        update_branch_status 内部会自动触发分支组汇聚检查。
        参数：
            db              (AsyncSession) : 异步数据库会话
            entity_type     (str)          : 实体类型（如 requirement）
            entity_id       (int)          : 实体ID（如 req_id）
            branch_node_id  (int)          : 分支节点ID
        返回：
            None
        """
        try:
            # 先确认该分支当前状态不是已完成/已跳过（避免重复操作）
            branch_stmt = select(WfBranchExecutionState).where(
                WfBranchExecutionState.entity_type == entity_type,
                WfBranchExecutionState.entity_id == entity_id,
                WfBranchExecutionState.branch_node_id == branch_node_id,
                WfBranchExecutionState.del_flag == 0,
            )
            branch_state = (await db.execute(branch_stmt)).scalar_one_or_none()
            if not branch_state or branch_state.branch_status in ('completed', 'skipped'):
                return

            completed_statuses = {'completed', 'closed'}

            # 统计该分支下的子任务
            task_total_stmt = select(func.count()).select_from(PMTask).where(
                PMTask.requirement_id == entity_id,
                PMTask.workflow_branch_id == branch_node_id,
                PMTask.del_flag == 0,
            )
            task_total = (await db.execute(task_total_stmt)).scalar() or 0

            task_done_stmt = select(func.count()).select_from(PMTask).where(
                PMTask.requirement_id == entity_id,
                PMTask.workflow_branch_id == branch_node_id,
                PMTask.del_flag == 0,
                PMTask.status.in_(completed_statuses),
            )
            task_done = (await db.execute(task_done_stmt)).scalar() or 0

            # 统计该分支下的子需求
            sub_req_total_stmt = select(func.count()).select_from(PMSubRequirement).where(
                PMSubRequirement.requirement_id == entity_id,
                PMSubRequirement.workflow_branch_id == branch_node_id,
                PMSubRequirement.del_flag == 0,
            )
            sub_req_total = (await db.execute(sub_req_total_stmt)).scalar() or 0

            sub_req_done_stmt = select(func.count()).select_from(PMSubRequirement).where(
                PMSubRequirement.requirement_id == entity_id,
                PMSubRequirement.workflow_branch_id == branch_node_id,
                PMSubRequirement.del_flag == 0,
                PMSubRequirement.status.in_(completed_statuses),
            )
            sub_req_done = (await db.execute(sub_req_done_stmt)).scalar() or 0

            total = task_total + sub_req_total
            done = task_done + sub_req_done

            # 无子任务和子需求时不自动完成分支（避免空分支误触发汇聚）
            if total == 0:
                return

            if done >= total:
                logger.info(
                    f"[分支自动完成] 分支 {branch_node_id} 下所有子项已完成 "
                    f"(任务 {task_done}/{task_total}, 子需求 {sub_req_done}/{sub_req_total})，"
                    f"自动标记分支为 completed"
                )
                await self.update_branch_status(
                    db, entity_type, entity_id, branch_node_id, 'completed'
                )
        except Exception as e:
            logger.error(
                f"[分支自动完成] 检查分支 {branch_node_id} 异常: {e}",
                exc_info=True,
            )

    # ------------------------------------------------------------------
    # 分支组流转时自动创建分支子任务
    # ------------------------------------------------------------------

    async def _create_branch_tasks(
        self,
        db: AsyncSession,
        entity_type: str,
        entity_id: int,
        branch_group_id: int,
        operator_name: Optional[str] = None,
    ) -> list:
        """
        当实体流转到分支组节点时，为每个分支自动创建子任务。
        若分支对应的动态角色已分配人员，则同步填充 assignee_ids 并发送通知；
        否则创建空指派的子任务，后续角色分配时再同步。
        参数：
            db              (AsyncSession)   : 异步数据库会话
            entity_type     (str)            : 实体类型
            entity_id       (int)            : 实体ID（需求ID）
            branch_group_id (int)            : 分支组节点ID
            operator_name   (str | None)     : 操作人名称
        返回：
            list: 创建的子任务字典列表
        """
        try:
            # 查询分支组下的所有分支子节点
            branch_stmt = select(WfWorkflowNode).where(
                WfWorkflowNode.parent_group_id == branch_group_id,
                WfWorkflowNode.node_type == 'branch',
                WfWorkflowNode.del_flag == 0,
            ).order_by(WfWorkflowNode.sort_order)
            branches = (await db.execute(branch_stmt)).scalars().all()

            if not branches:
                return []

            # 获取最新的 task_code 用于递增
            code_stmt = select(PMTask.task_code).order_by(desc(PMTask.task_code)).limit(1)
            last_code = (await db.execute(code_stmt)).scalar_one_or_none()
            next_code = int(last_code) + 1 if last_code and last_code.isdigit() else 10000001

            # 获取需求标题（用于通知内容）
            req_title = ''
            if entity_type == 'requirement':
                req_stmt = select(PMRequirement.title).where(
                    PMRequirement.req_id == entity_id
                )
                req_title = (await db.execute(req_stmt)).scalar_one_or_none() or ''

            created_tasks = []
            for branch in branches:
                # 检查该分支是否已有关联子任务（防止重复创建）
                existing_stmt = select(func.count()).select_from(PMTask).where(
                    PMTask.requirement_id == entity_id,
                    PMTask.workflow_branch_id == branch.node_id,
                    PMTask.del_flag == 0,
                )
                existing_count = (await db.execute(existing_stmt)).scalar() or 0
                if existing_count > 0:
                    logger.info(
                        f"[分支子任务] 分支 {branch.node_id}({branch.node_name}) "
                        f"已存在 {existing_count} 个子任务，跳过自动创建"
                    )
                    continue

                # 查找该分支节点关联的动态角色
                role_stmt = select(WfWorkflowDynamicRole).where(
                    WfWorkflowDynamicRole.node_id == branch.node_id,
                    WfWorkflowDynamicRole.del_flag == 0,
                )
                role_def = (await db.execute(role_stmt)).scalar_one_or_none()

                # 查询该角色是否已有人员分配
                assignee_user_ids = []
                if role_def:
                    assign_stmt = select(WfEntityRoleAssignment).where(
                        WfEntityRoleAssignment.entity_type == entity_type,
                        WfEntityRoleAssignment.entity_id == entity_id,
                        WfEntityRoleAssignment.role_key == role_def.role_key,
                        WfEntityRoleAssignment.del_flag == 0,
                    )
                    assignments = (await db.execute(assign_stmt)).scalars().all()
                    assignee_user_ids = [a.user_id for a in assignments if a.user_id]

                # 创建子任务
                task_title = f"{branch.node_name}"
                new_task = PMTask(
                    task_code=str(next_code),
                    title=task_title,
                    status='not_started',
                    priority='Medium',
                    requirement_id=entity_id if entity_type == 'requirement' else None,
                    workflow_branch_id=branch.node_id,
                    # 同时填充单值字段（待办查询用）和多值字段（详情展示用）
                    assignee_id=assignee_user_ids[0] if assignee_user_ids else None,
                    assignee_ids=json.dumps(assignee_user_ids) if assignee_user_ids else None,
                    create_by=operator_name or 'system',
                )
                db.add(new_task)
                await db.flush()
                next_code += 1

                created_tasks.append(new_task)

                # 如果已有指派人，发送通知
                if assignee_user_ids:
                    for uid in assignee_user_ids:
                        await self._send_task_notification(
                            db=db,
                            user_id=uid,
                            task_title=task_title,
                            req_title=req_title,
                            entity_id=entity_id,
                            task_id=new_task.task_id,
                        )

                logger.info(
                    f"[分支子任务] 创建子任务: {task_title} (task_id={new_task.task_id}) "
                    f"分支={branch.node_id}, 指派={assignee_user_ids or '待分配'}"
                )

            await db.commit()
            return [t.to_dict() for t in created_tasks]

        except Exception as e:
            logger.error(
                f"[分支子任务] 创建分支子任务异常: {entity_type}#{entity_id}, "
                f"分支组={branch_group_id}, 错误={e}",
                exc_info=True,
            )
            return []

    async def _send_task_notification(
        self,
        db: AsyncSession,
        user_id: int,
        task_title: str,
        req_title: str,
        entity_id: int,
        task_id: int,
    ) -> None:
        """
        向指定用户发送任务分配通知
        参数：
            db         (AsyncSession) : 异步数据库会话
            user_id    (int)          : 接收通知的用户ID
            task_title (str)          : 任务标题
            req_title  (str)          : 所属需求标题
            entity_id  (int)          : 需求ID
            task_id    (int)          : 任务ID
        返回：
            None
        """
        try:
            notification = SysNotification(
                user_id=user_id,
                title='任务分配通知',
                content=f'您被分配了新任务「{task_title}」（所属需求：{req_title}）',
                type='task_assign',
                target_id=entity_id,
                target_type='requirement',
            )
            db.add(notification)
        except Exception as e:
            logger.warning(f"[通知] 发送任务分配通知失败: user_id={user_id}, 错误={e}")

    # ------------------------------------------------------------------
    # 流转操作软提示信息填充
    # ------------------------------------------------------------------

    async def _fill_transition_hints(
        self,
        db: AsyncSession,
        transitions: list,
        entity_type: str,
        entity_id: int,
        current_node_id: int,
        workflow_id: int,
    ) -> None:
        """
        为流转操作列表填充软提示信息（如未通过的测试用例数量）。
        提示不阻塞操作，仅在前端展示警告提醒。
        参数：
            db              (AsyncSession) : 异步数据库会话
            transitions     (list)         : 流转操作列表（会原地修改）
            entity_type     (str)          : 实体类型
            entity_id       (int)          : 实体ID
            current_node_id (int)          : 当前节点ID
            workflow_id     (int)          : 工作流ID
        返回：
            None
        """
        try:
            # 查询当前节点的触发条件（用于判断需要提示哪些内容）
            cond_stmt = select(WfNodeTriggerCondition).where(
                WfNodeTriggerCondition.node_id == current_node_id,
                WfNodeTriggerCondition.workflow_id == workflow_id,
                WfNodeTriggerCondition.del_flag == 0,
            )
            conditions = (await db.execute(cond_stmt)).scalars().all()

            if not conditions:
                return

            hints = []
            for cond in conditions:
                config = cond.condition_config or {}

                if cond.condition_type == 'all_children_status':
                    child_types = config.get('child_types', [])
                    required_status = config.get('required_status', 'completed')

                    # 检查测试用例完成情况
                    if 'test_case' in child_types:
                        total, passed = await self._count_test_cases(
                            db, entity_type, entity_id,
                            {'passed', 'completed'} if required_status in ('passed', 'completed') else {required_status}
                        )
                        if total > 0 and passed < total:
                            hints.append(f"还有 {total - passed} 条测试用例未通过")

                    # 检查子任务完成情况
                    if 'task' in child_types:
                        total, done = await self._count_tasks(
                            db, entity_type, entity_id,
                            {'completed', 'closed'} if required_status == 'completed' else {required_status}
                        )
                        if total > 0 and done < total:
                            hints.append(f"还有 {total - done} 个子任务未完成")

                    # 检查子需求完成情况
                    if 'sub_requirement' in child_types:
                        total, done = await self._count_sub_requirements(
                            db, entity_type, entity_id,
                            {'completed', 'closed'} if required_status == 'completed' else {required_status}
                        )
                        if total > 0 and done < total:
                            hints.append(f"还有 {total - done} 个子需求未完成")

            # 将汇总提示信息附加到正向流转操作上
            if hints:
                hint_text = '；'.join(hints)
                for t in transitions:
                    if t.get('edge_type') == 'normal':
                        t['hint'] = hint_text
                        t['hint_level'] = 'warning'

        except Exception as e:
            logger.warning(f"[软提示] 生成提示信息异常: {e}")
