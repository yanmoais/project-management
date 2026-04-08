"""
执行数据库迁移：为 test_case 表添加 executed_at 字段
"""
import sys
import os

# 将项目根目录加入 sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pymysql
from backend_fastapi.core.config import settings

conn = pymysql.connect(
    host=settings.DB_HOST,
    port=settings.DB_PORT,
    user=settings.DB_USER,
    password=settings.DB_PASSWORD,
    database=settings.DB_NAME,
    charset='utf8mb4'
)
cursor = conn.cursor()

try:
    cursor.execute(
        "ALTER TABLE test_case ADD COLUMN executed_at DATETIME NULL DEFAULT NULL "
        "COMMENT '执行时间' AFTER update_time"
    )
    conn.commit()
    print('字段添加成功')
except Exception as e:
    if 'Duplicate column' in str(e):
        print('字段已存在，跳过添加')
    else:
        raise

cursor.execute(
    'UPDATE test_case SET executed_at = update_time '
    'WHERE case_status != 0 AND executed_at IS NULL'
)
conn.commit()
print(f'已回填 {cursor.rowcount} 条历史数据的执行时间')

cursor.close()
conn.close()
