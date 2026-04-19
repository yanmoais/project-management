# -*- coding: utf-8 -*-
"""
系统配置模块
配置来源：Apollo 配置中心（必须）> .env 文件（仅存 Apollo 连接信息）

说明：
  - .env 文件中【只允许】存放 Apollo 连接信息（APOLLO_META_SERVER 等五项），
    严禁在 .env 或代码中填写任何业务密码。
  - 数据库密码、飞书密钥等全部在 Apollo Portal 中配置，通过 HTTP 动态注入。
  - APOLLO_META_SERVER 为必填项，未配置时程序拒绝启动。
  - Apollo 连接失败时程序同样拒绝启动，以防止使用空密码连接数据库。
"""

import logging
from typing import Any, Dict

from pydantic_settings import BaseSettings

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    """
    系统配置类
    参数：
        所有字段均通过 .env（Apollo 连接信息）或 Apollo 配置中心（业务敏感信息）注入
    返回：
        Settings 单例实例
    """

    # ── Apollo 连接配置（.env 中唯一允许出现的配置项）─────────────
    # Apollo Config Service 地址，必填，不得留空
    APOLLO_META_SERVER: str
    # Apollo 应用 ID（需与 Portal 中创建的 AppId 完全一致）
    APOLLO_APP_ID: str = "project-management-platform"
    # Apollo 集群，默认 default
    APOLLO_CLUSTER: str = "default"
    # Apollo 命名空间，默认 application
    APOLLO_NAMESPACE: str = "application"
    # Apollo 命名空间访问密钥（Portal 中开启访问限制时填写）
    APOLLO_SECRET: str = ""

    # ── 项目基础配置 ─────────────────────────────────────────────
    PROJECT_NAME: str = "Project Management Platform"
    ALGORITHM: str = "HS256"
    # JWT Token 有效期：24 小时
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24

    # ── 以下字段全部由 Apollo 注入，代码中不设任何有效默认值 ────────
    # 在 Apollo Portal 中按 Key 名新增配置项后发布即可生效

    # 数据库密码（Apollo Key: DB_PASSWORD）
    SECRET_KEY: str = ""
    DB_HOST: str = "127.0.0.1"
    DB_PORT: int = 3306
    DB_USER: str = ""
    DB_PASSWORD: str = ""
    DB_NAME: str = "project_management_platform"
    AUTOMATION_DB_NAME: str = "automation"

    # Redis（Apollo Key: REDIS_HOST / REDIS_PORT）
    REDIS_HOST: str = "127.0.0.1"
    REDIS_PORT: int = 6379

    # 飞书（Apollo Key: FEISHU_APP_ID / FEISHU_APP_SECRET）
    FEISHU_APP_ID: str = ""
    FEISHU_APP_SECRET: str = ""

    # ── Dify AI 平台配置（已弃用，保留仅为历史数据兼容）────────────
    # 注意：当前主引擎已切换至 LangGraph + Ofox，以下配置不再用于生产流程
    DIFY_BASE_URL: str = ""
    DIFY_API_KEY: str = ""
    DIFY_DATASET_REQUIREMENT: str = ""
    DIFY_DATASET_API_DOC: str = ""
    DIFY_DATASET_TEST_CASE: str = ""
    DIFY_DATASET_DEFECT: str = ""
    DIFY_DATASET_STANDARD: str = ""

    # ── AI 引擎切换配置 ───────────────────────────────────────────
    AI_ENGINE_TYPE: str = "langgraph"

    # ── LangGraph 编排配置 ────────────────────────────────────────
    LANGGRAPH_CHECKPOINT_TYPE: str = "sqlite"
    LANGGRAPH_CHECKPOINT_URI: str = "data/checkpoints.db"
    LANGGRAPH_DURABILITY_MODE: str = "sync"

    # ── LLM 与向量检索配置 ───────────────────────────────────────
    LLM_PROVIDER: str = "ofox"
    LLM_API_KEY: str = ""
    LLM_API_BASE: str = "https://api.ofox.ai/v1"
    LLM_MODEL_NAME: str = "openai/gpt-5.4-nano"
    LLM_TEMPERATURE: float = 0.3
    LLM_MAX_TOKENS: int = 8192
    LLM_PROVIDER_ROUTING: str = ""
    LLM_FALLBACK_MODELS: str = ""
    LLM_MODELS_META: str = ""  # Apollo 动态注入的模型元信息（JSON 数组格式）
    LLM_REQUEST_TIMEOUT: int = 60

    # ── 自定义模型加密密钥（Apollo 注入，AES-256-GCM 加密用户 API Key）──
    CUSTOM_MODEL_ENCRYPT_KEY: str = ""
    EMBEDDING_MODEL: str = "openai/text-embedding-3-small"
    VECTOR_STORE_TYPE: str = "chroma"
    CHROMA_PERSIST_DIR: str = "data/chroma"
    PGVECTOR_CONNECTION_STRING: str = ""

    # ── RAG 检索配置 ─────────────────────────────────────────────
    RAG_TOP_K: int = 6
    RAG_CHUNK_SIZE: int = 900
    RAG_CHUNK_OVERLAP: int = 120
    RAG_MAX_CONTEXT_CHARS: int = 4000

    # ── 上下文治理配置 ───────────────────────────────────────────
    CONTEXT_BUDGET_HOT: float = 0.35
    CONTEXT_BUDGET_WARM: float = 0.20
    CONTEXT_BUDGET_COLD: float = 0.15
    CONTEXT_BUDGET_RESERVE: float = 0.30
    CONTEXT_COMPRESS_THRESHOLD: float = 0.70
    CONTEXT_FALLBACK_THRESHOLD: float = 0.85

    # ── Celery 配置 ──────────────────────────────────────────────
    CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP: bool = True

    # ── 动态生成的复合配置（使用 @property 确保热更新后立即生效）──

    @property
    def SQLALCHEMY_DATABASE_URI(self) -> str:
        """
        主数据库异步连接 URI（动态生成，热更新后立即生效）
        参数：
            无
        返回：
            str: aiomysql 连接字符串
        """
        return (
            f"mysql+aiomysql://{self.DB_USER}:{self.DB_PASSWORD}"
            f"@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
        )

    @property
    def SQLALCHEMY_BINDS(self) -> Dict[str, str]:
        """
        多数据库绑定配置（动态生成，热更新后立即生效）
        参数：
            无
        返回：
            dict: 数据库绑定字典
        """
        return {
            "automation": (
                f"mysql+aiomysql://{self.DB_USER}:{self.DB_PASSWORD}"
                f"@{self.DB_HOST}:{self.DB_PORT}/{self.AUTOMATION_DB_NAME}"
            )
        }

    @property
    def REDIS_URL(self) -> str:
        """
        Redis 主连接 URL（db=0）
        参数：
            无
        返回：
            str: Redis 连接字符串
        """
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/0"

    @property
    def CELERY_BROKER_URL(self) -> str:
        """
        Celery 消息队列连接 URL（db=1）
        参数：
            无
        返回：
            str: Redis 连接字符串
        """
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/1"

    @property
    def CELERY_RESULT_BACKEND(self) -> str:
        """
        Celery 结果后端连接 URL（db=2）
        参数：
            无
        返回：
            str: Redis 连接字符串
        """
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/2"

    class Config:
        case_sensitive = True
        env_file = ".env"


settings = Settings()

# ─────────────────────────────────────────────────────────────
# Apollo 配置注入（在模块加载时立即同步执行）
# 必须在 settings 实例化之后、db/session.py 导入之前完成，
# 确保数据库引擎使用的是 Apollo 中的正确密码。
# ─────────────────────────────────────────────────────────────

# 需要从 Apollo 动态注入的字段列表（与 Apollo 配置中心中的 Key 名一一对应）
_APOLLO_INJECTABLE_FIELDS = [
    "SECRET_KEY",
    "DB_HOST",
    "DB_PORT",
    "DB_USER",
    "DB_PASSWORD",
    "DB_NAME",
    "AUTOMATION_DB_NAME",
    "REDIS_HOST",
    "REDIS_PORT",
    "FEISHU_APP_ID",
    "FEISHU_APP_SECRET",
    "DIFY_BASE_URL",
    "DIFY_API_KEY",
    "DIFY_DATASET_REQUIREMENT",
    "DIFY_DATASET_API_DOC",
    "DIFY_DATASET_TEST_CASE",
    "DIFY_DATASET_DEFECT",
    "DIFY_DATASET_STANDARD",
    "AI_ENGINE_TYPE",
    "LANGGRAPH_CHECKPOINT_TYPE",
    "LANGGRAPH_CHECKPOINT_URI",
    "LANGGRAPH_DURABILITY_MODE",
    "LLM_PROVIDER",
    "LLM_API_KEY",
    "LLM_API_BASE",
    "LLM_MODEL_NAME",
    "LLM_TEMPERATURE",
    "LLM_MAX_TOKENS",
    "LLM_PROVIDER_ROUTING",
    "LLM_FALLBACK_MODELS",
    "LLM_MODELS_META",
    "LLM_REQUEST_TIMEOUT",
    "CUSTOM_MODEL_ENCRYPT_KEY",
    "EMBEDDING_MODEL",
    "VECTOR_STORE_TYPE",
    "CHROMA_PERSIST_DIR",
    "PGVECTOR_CONNECTION_STRING",
    "RAG_TOP_K",
    "RAG_CHUNK_SIZE",
    "RAG_CHUNK_OVERLAP",
    "RAG_MAX_CONTEXT_CHARS",
    "CONTEXT_BUDGET_HOT",
    "CONTEXT_BUDGET_WARM",
    "CONTEXT_BUDGET_COLD",
    "CONTEXT_BUDGET_RESERVE",
    "CONTEXT_COMPRESS_THRESHOLD",
    "CONTEXT_FALLBACK_THRESHOLD",
]

# 整数类型字段（Apollo 返回字符串，需转换）
_INT_FIELDS = {
    "DB_PORT",
    "REDIS_PORT",
    "LLM_MAX_TOKENS",
    "LLM_REQUEST_TIMEOUT",
    "RAG_TOP_K",
    "RAG_CHUNK_SIZE",
    "RAG_CHUNK_OVERLAP",
    "RAG_MAX_CONTEXT_CHARS",
}

# 浮点类型字段（Apollo 返回字符串，需转换）
_FLOAT_FIELDS = {
    "LLM_TEMPERATURE",
    "CONTEXT_BUDGET_HOT",
    "CONTEXT_BUDGET_WARM",
    "CONTEXT_BUDGET_COLD",
    "CONTEXT_BUDGET_RESERVE",
    "CONTEXT_COMPRESS_THRESHOLD",
    "CONTEXT_FALLBACK_THRESHOLD",
}


def _get_setting_default_value(field: str) -> Any:
    """
    获取配置字段的默认值
    参数：
        field (str): 配置字段名
    返回：
        Any: 字段默认值
    """
    model_field = Settings.model_fields.get(field)
    if model_field is None:
        return None
    if model_field.default_factory is not None:
        return model_field.default_factory()
    return model_field.default


def _convert_apollo_value(field: str, value: Any) -> Any:
    """
    将 Apollo 原始配置值转换为目标类型
    参数：
        field (str): 配置字段名
        value (Any): Apollo 原始值
    返回：
        Any: 转换后的配置值
    """
    if value in (None, ""):
        return _get_setting_default_value(field)
    if field in _INT_FIELDS:
        return int(value)
    if field in _FLOAT_FIELDS:
        return float(value)
    return value


def _apply_apollo_configs(apollo_configs: Dict[str, str]) -> None:
    """
    将 Apollo 配置字典中的值注入到 settings 对象
    参数：
        apollo_configs (dict): Apollo 返回的配置字典
    返回：
        None
    """
    for field in _APOLLO_INJECTABLE_FIELDS:
        if field not in apollo_configs:
            continue

        try:
            setattr(settings, field, _convert_apollo_value(field, apollo_configs.get(field)))
        except (TypeError, ValueError):
            logger.warning("Apollo 配置字段 %s 的值非法，已回退默认值", field)
            setattr(settings, field, _get_setting_default_value(field))


# ─────────────────────────────────────────────────────────────
# Apollo 配置注入（模块加载时立即同步执行，失败则拒绝启动）
# ─────────────────────────────────────────────────────────────

# 关键字段完整性校验清单：Apollo 注入完成后这些字段不能为空
_REQUIRED_FIELDS = ["SECRET_KEY", "DB_USER", "DB_PASSWORD"]

try:
    from backend_fastapi.core.apollo_client import ApolloConfigClient

    _apollo = ApolloConfigClient(
        meta_server=settings.APOLLO_META_SERVER,
        app_id=settings.APOLLO_APP_ID,
        cluster=settings.APOLLO_CLUSTER,
        namespace=settings.APOLLO_NAMESPACE,
        secret=settings.APOLLO_SECRET,
    )

    # 同步拉取一次配置（阻塞，确保 db/session.py 导入时已拿到最新值）
    if not _apollo.fetch_configs():
        if _apollo.get_last_error() == "NOT_FOUND":
            raise RuntimeError(
                f"[Apollo] 应用 '{settings.APOLLO_APP_ID}' 在 Apollo 中不存在（HTTP 404）。\n"
                "请完成以下步骤后重启服务：\n"
                f"  1. 打开 Apollo Portal：{settings.APOLLO_META_SERVER.replace(':8080', ':8070')}\n"
                "  2. 使用账号 apollo / 密码 admin 登录\n"
                f"  3. 点击 '+ 创建应用'，AppId 填写：{settings.APOLLO_APP_ID}\n"
                "  4. 进入应用，在 application 命名空间中添加以下配置项并发布：\n"
                "     SECRET_KEY / DB_HOST / DB_PORT / DB_USER / DB_PASSWORD / DB_NAME\n"
                "     AUTOMATION_DB_NAME / REDIS_HOST / REDIS_PORT\n"
                "     FEISHU_APP_ID / FEISHU_APP_SECRET"
            )
        raise RuntimeError(
            f"[Apollo] 无法连接到配置中心 {settings.APOLLO_META_SERVER}，"
            "请确认 Apollo Config Service 容器已启动（docker ps 查看 apollo-configservice 状态）。"
        )

    _apply_apollo_configs(_apollo.get_all())

    # 关键字段完整性校验：防止 Apollo 中漏配导致空密码运行
    missing = [f for f in _REQUIRED_FIELDS if not getattr(settings, f, "")]
    if missing:
        raise RuntimeError(
            f"[Apollo] 以下关键配置项在 Apollo 中未找到或值为空：{missing}。"
            "请在 Apollo Portal 中完成配置并发布后再启动服务。"
        )

    # 注册热更新回调（配置变更后自动同步到 settings）
    def _on_apollo_change(new_configs: Dict[str, str]) -> None:
        """
        Apollo 配置变更热更新回调
        参数：
            new_configs (dict): 最新全量配置字典
        返回：
            None
        """
        _apply_apollo_configs(new_configs)
        logger.info("[Apollo] 热更新完成，settings 配置已同步")

    _apollo.register_change_callback(_on_apollo_change)

    # 启动后台长轮询线程
    _apollo.start()
    logger.info(f"[Apollo] 配置中心连接成功：{settings.APOLLO_META_SERVER}")

except RuntimeError:
    # RuntimeError 是我们主动抛出的，直接向上传播终止进程
    raise
except Exception as _exc:
    raise RuntimeError(
        f"[Apollo] 初始化异常，服务拒绝启动。原因：{_exc}\n"
        "请检查 .env 中 APOLLO_META_SERVER 是否正确，以及 Apollo 服务是否运行。"
    ) from _exc
