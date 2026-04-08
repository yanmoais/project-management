# -*- coding: utf-8 -*-
"""
直接通过数据库会话测试工作流自动初始化+流转+子任务创建逻辑
"""
import asyncio
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from backend_fastapi.db.session import AsyncSessionLocal
from sqlalchemy import text
import logging

logging.basicConfig(level=logging.INFO, format='%(message)s')


async def main():
    async with AsyncSessionLocal() as db:
        from backend_fastapi.services.workflow_transition_service import WorkflowTransitionService
        from backend_fastapi.services.workflow_engine_service import WorkflowEngineService
        from backend_fastapi.models.workflow_models import WfEntityWorkflowState, WfWorkflowNode
        from sqlalchemy import select
        
        # 0. 先清理旧的工作流状态记录（如有）
        print('=== 0. 清理旧数据 ===')
        await db.execute(text("DELETE FROM wf_entity_workflow_state WHERE entity_type='requirement' AND entity_id=1"))
        await db.execute(text("DELETE FROM wf_branch_execution_state WHERE entity_type='requirement' AND entity_id=1"))
        await db.execute(text("DELETE FROM pm_task WHERE requirement_id=1"))
        await db.commit()
        print('  清理完成')
        
        # 1. 确认需求#1的基础信息
        req_row = (await db.execute(text("SELECT req_id, project_id, status FROM pm_requirement WHERE req_id=1"))).fetchone()
        print(f'\n=== 1. 需求#1: project_id={req_row[1]}, status={req_row[2]} ===')
        
        # 2. 自动初始化工作流
        print('\n=== 2. 自动初始化工作流 ===')
        _engine_svc = WorkflowEngineService()
        wf_def = await _engine_svc.resolve_workflow_for_entity(
            db, entity_type='requirement', project_id=req_row[1]
        )
        print(f'  找到工作流: workflow_id={wf_def["workflow_id"]}, name={wf_def.get("workflow_name", wf_def.get("name", "?"))}')
        
        _wf_transition = WorkflowTransitionService()
        init_result = await _wf_transition.init_entity_workflow(
            db=db,
            entity_type='requirement',
            entity_id=1,
            workflow_id=wf_def['workflow_id'],
        )
        print(f'  初始化完成: 节点={init_result["current_node_name"]}, status={init_result["current_status"]}')
        
        # 3. 查找 developing 节点
        print('\n=== 3. 流转到 developing 状态 ===')
        state = (await db.execute(select(WfEntityWorkflowState).where(
            WfEntityWorkflowState.entity_type == 'requirement',
            WfEntityWorkflowState.entity_id == 1,
            WfEntityWorkflowState.del_flag == 0
        ))).scalar_one_or_none()
        print(f'  当前状态: node_id={state.current_node_id}, status={state.current_status}')
        
        target_nodes = (await db.execute(select(WfWorkflowNode).where(
            WfWorkflowNode.workflow_id == wf_def['workflow_id'],
            WfWorkflowNode.node_key == 'developing',
            WfWorkflowNode.del_flag == 0
        ))).scalars().all()
        target_node = next((n for n in target_nodes if n.node_type in ['normal', 'branch_group']), target_nodes[0] if target_nodes else None)
        if not target_node:
            print('  错误: 找不到 developing 节点!')
            return
        
        print(f'  目标节点: node_id={target_node.node_id}, name={target_node.node_name}, type={target_node.node_type}')
        
        # 4. 执行流转（force=True）
        result = await _wf_transition.manual_transition(
            db=db,
            entity_type='requirement',
            entity_id=1,
            target_node_id=target_node.node_id,
            operator_id=1000,
            operator_name='蓝国剑',
            remark='[测试]状态直改触发',
            force=True
        )
        print(f'\n  流转完成: 最终节点={result.get("current_node_name")}, branch_states={len(result.get("branch_states", []))}个')
        
        # 5. 验证子任务
        print('\n=== 5. 验证子任务 ===')
        tasks = (await db.execute(text(
            "SELECT task_id, title, status, workflow_branch_id FROM pm_task WHERE requirement_id=1 AND del_flag=0"
        ))).fetchall()
        print(f'  子任务数量: {len(tasks)}')
        for t in tasks:
            print(f'    task_id={t[0]}, title={t[1]}, status={t[2]}, branch_id={t[3]}')
        
        # 6. 验证分支状态
        branches = (await db.execute(text(
            "SELECT exec_id, branch_group_id, branch_node_id, branch_status FROM wf_branch_execution_state WHERE entity_type='requirement' AND entity_id=1 AND del_flag=0"
        ))).fetchall()
        print(f'\n  分支状态数量: {len(branches)}')
        for b in branches:
            print(f'    exec_id={b[0]}, group_id={b[1]}, node_id={b[2]}, status={b[3]}')
        
        print('\n=== 测试完成 ===')
        if tasks:
            print('✓ 成功！工作流自动初始化+流转+子任务创建均正常工作。')
        else:
            print('✗ 失败！子任务未创建，请检查日志。')


if __name__ == '__main__':
    asyncio.run(main())
