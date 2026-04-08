"""
修复历史子任务数据：
1. 将 status='Pending' 改为 'not_started'
2. 从 assignee_ids JSON 回填 assignee_id 字段
"""
import asyncio
from backend_fastapi.db.session import AsyncSessionLocal
from sqlalchemy import text


async def fix_existing_tasks():
    """修复现存子任务的状态及负责人字段"""
    async with AsyncSessionLocal() as db:
        # 查看修复前状态
        result = await db.execute(
            text("SELECT task_id, title, status, assignee_id, assignee_ids FROM pm_task WHERE del_flag=0")
        )
        rows = result.fetchall()
        print("当前子任务列表:")
        for r in rows:
            print(f"  task_id={r[0]}, title={r[1]}, status={r[2]}, assignee_id={r[3]}, assignee_ids={r[4]}")

        # 修复 status: Pending -> not_started
        fix_sql_status = text("UPDATE pm_task SET status='not_started' WHERE status='Pending' AND del_flag=0")
        fix_status = await db.execute(fix_sql_status)
        print(f"修复 Pending->not_started: {fix_status.rowcount} 条")

        # 修复 assignee_id：从 assignee_ids JSON 数组取第一个元素回填
        fix_sql_assignee = text("""
            UPDATE pm_task
            SET assignee_id = CAST(JSON_UNQUOTE(JSON_EXTRACT(assignee_ids, '$[0]')) AS UNSIGNED)
            WHERE assignee_id IS NULL
              AND assignee_ids IS NOT NULL
              AND assignee_ids != 'null'
              AND assignee_ids != '[]'
              AND JSON_LENGTH(assignee_ids) > 0
              AND del_flag = 0
        """)
        fix_assignee = await db.execute(fix_sql_assignee)
        print(f"回填 assignee_id: {fix_assignee.rowcount} 条")

        await db.commit()

        # 查看修复后状态
        result2 = await db.execute(
            text("SELECT task_id, title, status, assignee_id, assignee_ids FROM pm_task WHERE del_flag=0")
        )
        rows2 = result2.fetchall()
        print("\n修复后子任务列表:")
        for r in rows2:
            print(f"  task_id={r[0]}, title={r[1]}, status={r[2]}, assignee_id={r[3]}, assignee_ids={r[4]}")

        print("\n✓ 历史数据修复完成")


if __name__ == "__main__":
    asyncio.run(fix_existing_tasks())
