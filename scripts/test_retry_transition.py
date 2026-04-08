"""
测试重新流转到开发中时是否正确处理已存在的分支状态（不报唯一键冲突）
"""
import asyncio
from backend_fastapi.db.session import AsyncSessionLocal
from sqlalchemy import text
from backend_fastapi.services.workflow_transition_service import WorkflowTransitionService


async def test_retry_transition():
    """验证重复流转到 developing 时 init_branch_states 的幂等性"""
    # 先打印当前状态
    async with AsyncSessionLocal() as db:
        r = await db.execute(text(
            "SELECT state_id, current_node_id, current_status, current_node_name "
            "FROM wf_entity_workflow_state WHERE entity_type='requirement' AND entity_id=1"
        ))
        row = r.first()
        print(f"当前工作流状态: node_id={row[1]}, status={row[2]}, name={row[3]}")

        r2 = await db.execute(text(
            "SELECT exec_id, branch_node_id, branch_status, del_flag "
            "FROM wf_branch_execution_state WHERE entity_type='requirement' AND entity_id=1"
        ))
        print("现有分支执行状态:")
        for row in r2.fetchall():
            print(f"  exec_id={row[0]}, node_id={row[1]}, status={row[2]}, del_flag={row[3]}")

    # 执行重新流转
    async with AsyncSessionLocal() as db:
        svc = WorkflowTransitionService()
        try:
            result = await svc.manual_transition(
                db=db,
                entity_type='requirement',
                entity_id=1,
                target_status='developing',
                operator_id=1000,
                operator_name='测试',
                force=True
            )
            print(f"流转成功: status={result.get('current_status')}, node={result.get('current_node_name')}")
        except Exception as e:
            import traceback
            traceback.print_exc()
            return

    # 打印流转后状态
    async with AsyncSessionLocal() as db:
        r3 = await db.execute(text(
            "SELECT exec_id, branch_node_id, branch_status, del_flag "
            "FROM wf_branch_execution_state WHERE entity_type='requirement' AND entity_id=1"
        ))
        print("流转后分支执行状态:")
        for row in r3.fetchall():
            print(f"  exec_id={row[0]}, node_id={row[1]}, status={row[2]}, del_flag={row[3]}")

        r4 = await db.execute(text(
            "SELECT task_id, title, status, assignee_id, del_flag FROM pm_task WHERE requirement_id=1"
        ))
        print("子任务列表:")
        for row in r4.fetchall():
            print(f"  task_id={row[0]}, title={row[1]}, status={row[2]}, assignee_id={row[3]}, del_flag={row[4]}")

    print("\n✓ 重新流转测试通过，无唯一键冲突")


if __name__ == "__main__":
    asyncio.run(test_retry_transition())
