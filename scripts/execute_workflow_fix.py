# -*- coding: utf-8 -*-
"""
修正执行：工作流管理模块的 ALTER TABLE 和菜单数据补充
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend_fastapi.core.config import settings
import pymysql

conn = pymysql.connect(
    host=settings.DB_HOST,
    port=settings.DB_PORT,
    user=settings.DB_USER,
    password=settings.DB_PASSWORD,
    database=settings.DB_NAME,
    charset='utf8mb4',
    autocommit=False
)
cursor = conn.cursor()

# 1. 给 pm_task 添加 workflow_branch_id 字段
alter_stmts = [
    "ALTER TABLE pm_task ADD COLUMN workflow_branch_id BIGINT COMMENT '关联的工作流分支节点ID' AFTER sub_requirement_id",
    "ALTER TABLE pm_sub_requirement ADD COLUMN workflow_branch_id BIGINT COMMENT '关联的工作流分支节点ID' AFTER parent_sub_id",
]

for stmt in alter_stmts:
    try:
        cursor.execute(stmt)
        print(f"[OK] {stmt[:60]}...")
    except Exception as e:
        # 如果字段已存在，忽略错误
        if "Duplicate column" in str(e):
            print(f"[跳过] 字段已存在: {stmt[:60]}...")
        else:
            print(f"[ERROR] {stmt[:60]}... => {e}")

# 2. 插入工作流管理菜单
try:
    cursor.execute(
        "INSERT INTO sys_menu (menu_name, parent_id, menu_sort, path, component, menu_type, status, menu_key, create_by, create_time) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())",
        ('工作流管理', 0, 15, 'workflow', None, 'M', 1, 'workflow', 'system')
    )
    print("[OK] 插入顶级菜单: 工作流管理")
except Exception as e:
    print(f"[ERROR] 插入顶级菜单 => {e}")

# 获取工作流管理菜单ID
cursor.execute(
    "SELECT menu_id FROM sys_menu WHERE menu_name='工作流管理' AND parent_id=0 ORDER BY menu_id DESC LIMIT 1"
)
row = cursor.fetchone()
if row:
    parent_id = row[0]
    print(f"工作流管理菜单 ID: {parent_id}")

    child_menus = [
        ('工作流配置', parent_id, 1, 'config', 'WorkflowMgt/WorkflowListView', 'C', 1, 'workflow:config:list'),
        ('工作流编辑器', parent_id, 2, 'editor/:id?', 'WorkflowMgt/WorkflowEditorView', 'C', 1, 'workflow:config:edit'),
        ('工作流模板', parent_id, 3, 'templates', 'WorkflowMgt/WorkflowTemplateView', 'C', 1, 'workflow:template:list'),
    ]
    for m in child_menus:
        try:
            cursor.execute(
                "INSERT INTO sys_menu (menu_name, parent_id, menu_sort, path, component, menu_type, status, menu_key, create_by, create_time) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())",
                (m[0], m[1], m[2], m[3], m[4], m[5], m[6], m[7], 'system')
            )
            print(f"[OK] 插入子菜单: {m[0]}")
        except Exception as e:
            print(f"[ERROR] 子菜单 {m[0]} => {e}")
else:
    print("[ERROR] 未找到工作流管理菜单")

conn.commit()
cursor.close()
conn.close()
print("\n全部修正语句执行完毕")
