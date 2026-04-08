# -*- coding: utf-8 -*-
"""
验证需求#1状态直改是否能正确触发工作流初始化+流转+子任务创建
"""
import asyncio
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from backend_fastapi.db.session import AsyncSessionLocal
from sqlalchemy import text


async def main():
    async with AsyncSessionLocal() as db:
        # 1. 检查 wf_entity_workflow_state 状态
        rows = (await db.execute(text(
            "SELECT entity_id, workflow_id, current_node_id, current_status, current_node_name "
            "FROM wf_entity_workflow_state "
            "WHERE entity_type='requirement' AND entity_id=1 AND del_flag=0"
        ))).fetchall()
        print('=== 需求#1 工作流状态 ===')
        if rows:
            for r in rows:
                print(f'  entity_id={r[0]}, workflow_id={r[1]}, current_node_id={r[2]}, '
                      f'current_status={r[3]}, current_node_name={r[4]}')
        else:
            print('  未找到工作流状态 -> 需要自动初始化')
        
        # 2. 查看该项目的工作流定义是否存在
        project_id = (await db.execute(text(
            "SELECT project_id FROM pm_requirement WHERE req_id=1"
        ))).scalar_one_or_none()
        print(f'\n=== 需求#1 所属项目: {project_id} ===')
        
        if project_id:
            wf_rows = (await db.execute(text(
                "SELECT workflow_id, workflow_name, scope_type, entity_type, is_active "
                "FROM wf_workflow_definition WHERE del_flag=0 AND is_active=1 "
                "AND entity_type='requirement' ORDER BY scope_type"
            ))).fetchall()
            print('\n=== 可用的工作流定义 ===')
            for w in wf_rows:
                print(f'  workflow_id={w[0]}, name={w[1]}, scope={w[2]}, entity_type={w[3]}, active={w[4]}')
            
            if wf_rows:
                workflow_id = wf_rows[0][0]
                
                nodes = (await db.execute(text(
                    f"SELECT node_id, node_key, node_name, node_type, parent_group_id "
                    f"FROM wf_workflow_node WHERE workflow_id={workflow_id} AND del_flag=0 ORDER BY sort_order"
                ))).fetchall()
                print(f'\n=== 工作流#{workflow_id} 所有节点 ===')
                for n in nodes:
                    print(f'  node_id={n[0]}, key={n[1]}, name={n[2]}, type={n[3]}, parent_group_id={n[4]}')
                    
                edges = (await db.execute(text(
                    f"SELECT edge_id, source_node_id, target_node_id, edge_type, edge_label "
                    f"FROM wf_workflow_edge WHERE workflow_id={workflow_id} AND del_flag=0 ORDER BY edge_id"
                ))).fetchall()
                print(f'\n=== 工作流#{workflow_id} 所有连线 ===')
                for e in edges:
                    src_name = next((n[2] for n in nodes if n[0] == e[1]), '???')
                    tgt_name = next((n[2] for n in nodes if n[0] == e[2]), '???')
                    print(f'  edge_id={e[0]}, [{src_name}(id={e[1]})] -> [{tgt_name}(id={e[2]})], type={e[3]}')
                
                trigger_edges = [e for e in edges if e[3] == 'trigger']
                print(f'\n=== trigger 类型连线 ({len(trigger_edges)} 条) ===')
                for e in trigger_edges:
                    src_name = next((n[2] for n in nodes if n[0] == e[1]), '???')
                    tgt_name = next((n[2] for n in nodes if n[0] == e[2]), '???')
                    print(f'  edge_id={e[0]}, [{src_name}(id={e[1]})] -> [{tgt_name}(id={e[2]})]')
                if not trigger_edges:
                    print('  *** 警告: 无触发边! ***')
        
        # 3. 查询子任务
        tasks = (await db.execute(text(
            "SELECT task_id, title, status, workflow_branch_id, requirement_id "
            "FROM pm_task WHERE requirement_id=1 AND del_flag=0"
        ))).fetchall()
        print(f'\n=== 需求#1 子任务 ===')
        for t in tasks:
            print(f'  task_id={t[0]}, title={t[1]}, status={t[2]}, branch_id={t[3]}, req_id={t[4]}')
        if not tasks:
            print('  无子任务!')


if __name__ == '__main__':
    asyncio.run(main())
