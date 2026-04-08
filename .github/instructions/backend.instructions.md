---
applyTo: "backend_fastapi/**"
---

# 后端编码规范（FastAPI）

适用范围：`backend_fastapi/` 目录下的所有 Python 文件。

## 强制规则

### 注释与文档
- 所有类和函数【必须】包含中文 Docstring，格式：
  ```python
  """
  功能描述（一句话）
  参数：
      参数名 (类型): 说明
  返回：
      类型: 说明
  """
  ```
- 禁止任何英文注释，包括行内注释。

### 架构分层
- 业务逻辑【必须】写在 `backend_fastapi/services/` 的 Service 类中。
- 路由文件（`routes/`）只做参数解析、权限校验和调用 Service，不写业务逻辑。
- 新路由文件编写完成后，【必须】在 `backend_fastapi/main.py` 注册 `app.include_router(...)`。

### 数据库操作
- 编写任何 DB 读写前，必须先查询 `backend_fastapi/models/` 确认字段名。
- 字段名与数据库表列名必须 1:1 精确匹配，禁止缩写或推测。
- 配置读取：数据库连接信息统一从 `backend_fastapi/core/config.py` 读取，严禁硬编码。
- DDL 变更：所有新表或字段变更，必须新建 SQL 文件写入 `db_updates/`，禁止直接修改已有 SQL 文件。

### 代码质量
- 禁止 `pass` 占位的空方法体，必须实现完整逻辑。
- 新增方法时，检查调用方与被调用方的参数签名一致性。
