"""执行 pm_defect.description 列类型变更为 LONGTEXT"""
import sys
sys.path.insert(0, '.')
from backend_fastapi.core.config import settings

db_uri = settings.SQLALCHEMY_DATABASE_URI.replace('+aiomysql', '+pymysql')
# 提取连接参数
import pymysql
from urllib.parse import urlparse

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
        # 先查看当前列类型
        cursor.execute("SHOW COLUMNS FROM pm_defect WHERE Field='description'")
        row = cursor.fetchone()
        print(f"变更前列类型: {row}")
        
        # 执行变更
        cursor.execute("ALTER TABLE pm_defect MODIFY COLUMN description LONGTEXT")
        conn.commit()
        print("ALTER TABLE 执行成功")
        
        # 验证变更
        cursor.execute("SHOW COLUMNS FROM pm_defect WHERE Field='description'")
        row = cursor.fetchone()
        print(f"变更后列类型: {row}")
finally:
    conn.close()
