# -*- coding: utf-8 -*-
"""
执行 LangGraph v5 数据库迁移
追加 ai_generation_session 和 ai_knowledge_document 缺失字段
"""
import pymysql
import sys
sys.path.insert(0, '.')
from backend_fastapi.core.config import settings

conn = pymysql.connect(
    host=settings.DB_HOST,
    port=settings.DB_PORT,
    user=settings.DB_USER,
    password=settings.DB_PASSWORD,
    database=settings.DB_NAME,
    autocommit=True,
    charset='utf8mb4'
)
cursor = conn.cursor()

sqls = [
    "ALTER TABLE ai_generation_session ADD COLUMN langgraph_thread_id VARCHAR(128) DEFAULT NULL COMMENT 'LangGraph线程ID' AFTER dify_conversation_id",
    "ALTER TABLE ai_generation_session ADD COLUMN current_phase VARCHAR(32) DEFAULT NULL COMMENT '当前执行阶段' AFTER status",
    "ALTER TABLE ai_generation_session ADD COLUMN quality_review_json JSON DEFAULT NULL COMMENT '质量评审结果' AFTER generated_cases_json",
    "ALTER TABLE ai_generation_session ADD COLUMN automation_results_json JSON DEFAULT NULL COMMENT '自动化执行结果' AFTER quality_review_json",
    "ALTER TABLE ai_generation_session ADD COLUMN context_budget_json JSON DEFAULT NULL COMMENT '上下文预算信息' AFTER automation_results_json",
    "ALTER TABLE ai_generation_session ADD COLUMN compact_memory_json JSON DEFAULT NULL COMMENT '压缩记忆摘要' AFTER context_budget_json",
    "ALTER TABLE ai_generation_session ADD COLUMN artifact_count INT DEFAULT 0 COMMENT '关联产物数量' AFTER compact_memory_json",
    "ALTER TABLE ai_generation_session ADD UNIQUE INDEX idx_langgraph_thread_id (langgraph_thread_id)",
    "ALTER TABLE ai_knowledge_document ADD COLUMN vector_collection_name VARCHAR(128) DEFAULT NULL COMMENT '向量集合名称' AFTER dify_document_id",
    "ALTER TABLE ai_knowledge_document ADD COLUMN vector_document_id VARCHAR(128) DEFAULT NULL COMMENT '向量文档ID' AFTER vector_collection_name",
]

for i, sql in enumerate(sqls):
    try:
        cursor.execute(sql)
        print(f"[{i+1}/{len(sqls)}] 成功")
    except pymysql.err.OperationalError as e:
        if e.args[0] == 1060:  # 字段已存在
            print(f"[{i+1}/{len(sqls)}] 跳过(已存在): {e.args[1]}")
        else:
            print(f"[{i+1}/{len(sqls)}] 失败: {e}")
    except Exception as e:
        print(f"[{i+1}/{len(sqls)}] 失败: {e}")

# 验证
cursor.execute("SHOW COLUMNS FROM ai_generation_session")
cols1 = [r[0] for r in cursor.fetchall()]
cursor.execute("SHOW COLUMNS FROM ai_knowledge_document")
cols2 = [r[0] for r in cursor.fetchall()]

print(f"\nai_generation_session 字段({len(cols1)}): {cols1}")
print(f"ai_knowledge_document 字段({len(cols2)}): {cols2}")

# 检查关键字段
missing = []
for col in ['langgraph_thread_id', 'current_phase', 'quality_review_json']:
    if col not in cols1:
        missing.append(f"ai_generation_session.{col}")
for col in ['vector_collection_name', 'vector_document_id']:
    if col not in cols2:
        missing.append(f"ai_knowledge_document.{col}")

if missing:
    print(f"\n❌ 仍缺失: {missing}")
else:
    print("\n✅ 全部字段已就绪")

# 执行 CREATE TABLE 语句
import re
with open('db_updates/20260411_ai_testcase_langgraph_v5.sql', 'r', encoding='utf-8') as f:
    content = f.read()

creates = re.findall(r'(CREATE TABLE IF NOT EXISTS.*?;)', content, re.DOTALL)
print(f"\n=== 执行 {len(creates)} 条 CREATE TABLE ===")

for i, sql in enumerate(creates):
    table = re.search(r'CREATE TABLE IF NOT EXISTS `?(\w+)`?', sql)
    name = table.group(1) if table else f'第{i+1}条'
    try:
        cursor.execute(sql)
        print(f"[{i+1}/{len(creates)}] {name} - 成功")
    except Exception as e:
        print(f"[{i+1}/{len(creates)}] {name} - {e}")

# 验证所有 ai_ 表
cursor.execute(
    "SELECT TABLE_NAME FROM information_schema.TABLES WHERE TABLE_SCHEMA=%s AND TABLE_NAME LIKE 'ai_%%'",
    (settings.DB_NAME,)
)
tables = [r[0] for r in cursor.fetchall()]
print(f"\n当前 ai_ 前缀表({len(tables)}): {tables}")

conn.close()
