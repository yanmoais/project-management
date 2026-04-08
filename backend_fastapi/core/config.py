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
from typing import Dict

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

    # ── Dify AI 平台配置（Apollo Key 对应注入）────────────────────
    DIFY_BASE_URL: str = "http://localhost/v1"
    DIFY_API_KEY: str = ""
    DIFY_DATASET_REQUIREMENT: str = ""
    DIFY_DATASET_API_DOC: str = ""
    DIFY_DATASET_TEST_CASE: str = ""
    DIFY_DATASET_DEFECT: str = ""
    DIFY_DATASET_STANDARD: str = ""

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
]

# 整数类型字段（Apollo 返回字符串，需转换）
_INT_FIELDS = {"DB_PORT", "REDIS_PORT"}


def _apply_apollo_configs(apollo_configs: Dict[str, str]) -> None:
    """
    将 Apollo 配置字典中的值注入到 settings 对象
    参数：
        apollo_configs (dict): Apollo 返回的配置字典
    返回：
        None
    """
    for field in _APOLLO_INJECTABLE_FIELDS:
        val = apollo_configs.get(field, "")
        if val:
            setattr(settings, field, int(val) if field in _INT_FIELDS else val)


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
