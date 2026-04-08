"""排查所有数据库表中 TEXT 类型字段，找出可能存储富文本/附件/图片的列"""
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
try:
    with conn.cursor() as cursor:
        # 查询所有 TEXT 类型的列（不含已经是 LONGTEXT/MEDIUMTEXT 的）
        cursor.execute("""
            SELECT TABLE_NAME, COLUMN_NAME, DATA_TYPE, CHARACTER_MAXIMUM_LENGTH
            FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = DATABASE()
              AND DATA_TYPE = 'text'
            ORDER BY TABLE_NAME, COLUMN_NAME
        """)
        rows = cursor.fetchall()
        print(f"共发现 {len(rows)} 个 TEXT 类型字段:\n")
        print(f"{'表名':<40} {'列名':<30} {'类型':<10} {'最大长度'}")
        print("-" * 100)
        for row in rows:
            print(f"{row[0]:<40} {row[1]:<30} {row[2]:<10} {row[3]}")
finally:
    conn.close()
