"""批量执行 TEXT -> LONGTEXT 迁移"""
import sys
sys.path.insert(0, '.')
from backend_fastapi.core.config import settings
import pymysql
from urllib.parse import urlparse

db_uri = settings.SQLALCHEMY_DATABASE_URI.replace('+aiomysql', '+pymysql')
parsed = urlparse(db_uri.replace('mysql+pymysql://', 'mysql://'))
conn = pymysql.connect(
    host=parsed.hostname,
    port=parsed.port or 3306,
    user=parsed.username,
    password=parsed.password,
    database=parsed.path.lstrip('/'),
    charset='utf8mb4'
)

# 需要变更的表和列
alterations = [
    ("pm_requirement", "description"),
    ("pm_requirement", "attachments"),
    ("pm_sub_requirement", "attachments"),
    ("pm_defect", "attachments"),
    ("pm_project", "description"),
    ("pm_release", "description"),
    ("pm_release_plan", "release_note"),
    ("pm_release_plan", "risk_assessment"),
    ("pm_release_plan", "rollback_plan"),
    ("test_case", "steps"),
    ("test_case", "expected_result"),
    ("test_case", "pre_condition"),
    ("sys_notice", "notice_content"),
    ("sys_notification", "content"),
]

try:
    with conn.cursor() as cursor:
        for table, column in alterations:
            try:
                sql = f"ALTER TABLE {table} MODIFY COLUMN {column} LONGTEXT"
                cursor.execute(sql)
                conn.commit()
                print(f"✓ {table}.{column} -> LONGTEXT")
            except Exception as e:
                print(f"✗ {table}.{column} 失败: {e}")

        # 验证结果
        print("\n===== 验证结果 =====")
        cursor.execute("""
            SELECT TABLE_NAME, COLUMN_NAME, DATA_TYPE
            FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = DATABASE()
              AND DATA_TYPE IN ('text', 'longtext')
              AND COLUMN_NAME IN ('description', 'attachments', 'release_note', 
                                  'risk_assessment', 'rollback_plan', 'steps',
                                  'expected_result', 'pre_condition', 'notice_content', 'content')
            ORDER BY TABLE_NAME, COLUMN_NAME
        """)
        for row in cursor.fetchall():
            print(f"  {row[0]}.{row[1]} = {row[2]}")
finally:
    conn.close()
