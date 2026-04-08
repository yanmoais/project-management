# -*- coding: utf-8 -*-
"""
模拟通过 update_requirement 接口将需求#1从 tech_review 改为 developing
验证工作流自动初始化 + 流转 + 子任务创建
"""
import asyncio
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import aiohttp


async def main():
    base_url = 'http://localhost:9099'
    
    # 1. 先登录获取 token
    async with aiohttp.ClientSession() as session:
        login_resp = await session.post(f'{base_url}/api/login', json={
            'email': 'admin@sparkgameco.com',
            'password': 'admin123'
        })
        login_data = await login_resp.json()
        if login_data.get('code') != 200:
            print(f'登录失败: {login_data}')
            # 尝试其他账号
            login_resp = await session.post(f'{base_url}/api/login', json={
                'email': 'wangwei@sparkgameco.com',
                'password': '123456'
            })
            login_data = await login_resp.json()
            if login_data.get('code') != 200:
                print(f'登录再次失败: {login_data}')
                return
        
        token = login_data['data']['token']
        headers = {'Authorization': f'Bearer {token}'}
        print(f'登录成功，token: {token[:20]}...')
        
        # 2. 先将需求#1的状态改为 tech_review（reset）
        print('\n=== 重置状态为 tech_review ===')
        reset_resp = await session.put(
            f'{base_url}/api/requirement/update',
            json={'req_id': 1, 'status': 'tech_review', 'title': '【合规系统】V1.6.0操作日志&全文搜索', 'type': 'product'},
            headers=headers
        )
        reset_data = await reset_resp.json()
        print(f'重置结果: code={reset_data.get("code")}, status={reset_data.get("data", {}).get("status")}')
        
        # 3. 将需求#1的状态改为 developing
        print('\n=== 触发: tech_review → developing ===')
        update_resp = await session.put(
            f'{base_url}/api/requirement/update',
            json={'req_id': 1, 'status': 'developing', 'title': '【合规系统】V1.6.0操作日志&全文搜索', 'type': 'product'},
            headers=headers
        )
        update_data = await update_resp.json()
        print(f'更新结果: code={update_data.get("code")}, status={update_data.get("data", {}).get("status")}')
        
        # 4. 检查子任务是否创建了
        print('\n=== 检查子任务 ===')
        from backend_fastapi.db.session import AsyncSessionLocal
        from sqlalchemy import text
        async with AsyncSessionLocal() as db:
            # 检查工作流状态
            rows = (await db.execute(text(
                "SELECT entity_id, workflow_id, current_node_id, current_status, current_node_name "
                "FROM wf_entity_workflow_state "
                "WHERE entity_type='requirement' AND entity_id=1 AND del_flag=0"
            ))).fetchall()
            print('工作流状态:')
            for r in rows:
                print(f'  workflow_id={r[1]}, current_node_id={r[2]}, status={r[3]}, name={r[4]}')
            
            # 检查子任务
            tasks = (await db.execute(text(
                "SELECT task_id, title, status, workflow_branch_id "
                "FROM pm_task WHERE requirement_id=1 AND del_flag=0"
            ))).fetchall()
            print(f'\n子任务 ({len(tasks)} 个):')
            for t in tasks:
                print(f'  task_id={t[0]}, title={t[1]}, status={t[2]}, branch_id={t[3]}')
            if not tasks:
                print('  无子任务!')
            
            # 检查分支状态
            branches = (await db.execute(text(
                "SELECT exec_id, branch_group_id, branch_node_id, branch_status "
                "FROM wf_branch_execution_state "
                "WHERE entity_type='requirement' AND entity_id=1 AND del_flag=0"
            ))).fetchall()
            print(f'\n分支状态 ({len(branches)} 个):')
            for b in branches:
                print(f'  exec_id={b[0]}, group_id={b[1]}, node_id={b[2]}, status={b[3]}')


if __name__ == '__main__':
    asyncio.run(main())
