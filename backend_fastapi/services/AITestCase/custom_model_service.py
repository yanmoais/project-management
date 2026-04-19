# -*- coding: utf-8 -*-
"""
自定义模型配置业务逻辑服务
功能：处理用户自定义 LLM 模型的 CRUD、API Key 加密存储与归属校验
"""

import base64
import logging
import os
from typing import Optional, List
from urllib.parse import urlparse

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import select, update, and_
from sqlalchemy.exc import OperationalError, ProgrammingError
from sqlalchemy.ext.asyncio import AsyncSession

from backend_fastapi.core.config import settings
from backend_fastapi.models.ai_testcase_models import AICustomModelConfig

logger = logging.getLogger(__name__)


class CustomModelService:
    """
    自定义模型配置服务类
    功能：封装自定义模型 CRUD、API Key AES-256-GCM 加密/解密、默认模型互斥等业务逻辑
    """

    @staticmethod
    def _is_available_models_migration_pending(exc: Exception) -> bool:
        """
        判断可用模型查询异常是否属于预期的迁移未完成场景
        参数：
            exc (Exception): 数据库异常对象
        返回：
            bool: 是否允许按临时降级处理
        """
        error_text = f"{exc} {getattr(exc, 'orig', '') or ''}".lower()
        table_missing_tokens = ("doesn't exist", "no such table", "undefined table")
        integer_mismatch_tokens = (
            "incorrect integer value",
            "data truncated",
            "out of range",
            "integer out of range",
            "invalid input syntax for type bigint",
            "numeric value out of range",
        )
        column_error_tokens = (
            "unknown column",
            "no such column",
            "undefined column",
            "has no column named",
        )

        if "ai_custom_model_config" in error_text and any(token in error_text for token in table_missing_tokens):
            return True
        if any(token in error_text for token in integer_mismatch_tokens):
            return True
        return "owner_user_id" in error_text and any(token in error_text for token in column_error_tokens)

    @staticmethod
    def _get_encrypt_key() -> bytes:
        """
        获取 AES-256-GCM 加密密钥（32 字节）
        参数：
            无
        返回：
            bytes: 32 字节加密密钥
        异常：
            ValueError: 密钥未配置或长度不正确
        """
        raw_key = getattr(settings, "CUSTOM_MODEL_ENCRYPT_KEY", "") or ""
        if not raw_key.strip():
            raise ValueError("自定义模型加密密钥（CUSTOM_MODEL_ENCRYPT_KEY）未配置，请在 Apollo 中设置")
        normalized_raw_key = raw_key.strip()
        # 兼容直接配置 32 字节明文密钥的场景，避免误按 Base64 解码导致长度异常
        if len(normalized_raw_key.encode("utf-8")) == 32:
            key_bytes = normalized_raw_key.encode("utf-8")
        else:
            padded_key = normalized_raw_key + ("=" * (-len(normalized_raw_key) % 4))
            try:
                key_bytes = base64.b64decode(padded_key, validate=True)
            except Exception:
                key_bytes = normalized_raw_key.encode("utf-8")
        if len(key_bytes) != 32:
            raise ValueError(
                f"加密密钥长度不正确，预期 32 字节（AES-256），实际 {len(key_bytes)} 字节。"
                "请在 Apollo 中配置 32 字节的 Base64 编码密钥"
            )
        return key_bytes

    @staticmethod
    def _normalize_api_base_url(api_base_url: str) -> str:
        """
        规范化并校验 API Base URL，仅允许 http 或 https 地址
        参数：
            api_base_url (str): 用户提交的 API 基础地址
        返回：
            str: 规范化后的地址
        异常：
            ValueError: 地址非法时抛出
        """
        normalized_url = str(api_base_url or "").strip().rstrip("/")
        parsed = urlparse(normalized_url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("API Base URL 必须是合法的 http 或 https 地址")
        return normalized_url

    @staticmethod
    def _normalize_required_text(value: str, field_name: str) -> str:
        """
        规范化必填文本字段，禁止仅由空白字符组成
        参数：
            value (str): 原始文本
            field_name (str): 字段中文名
        返回：
            str: 去除首尾空白后的文本
        异常：
            ValueError: 为空时抛出
        """
        normalized_value = str(value or "").strip()
        if not normalized_value:
            raise ValueError(f"{field_name}不能为空")
        return normalized_value

    @staticmethod
    def _mask_plain_api_key(plaintext: str) -> str:
        """
        对明文 API Key 生成脱敏展示串
        参数：
            plaintext (str): 解密后的明文 API Key
        返回：
            str: 脱敏后的展示字符串
        """
        normalized_plaintext = str(plaintext or "").strip()
        if not normalized_plaintext:
            return "****"
        prefix_length = 3 if normalized_plaintext.startswith("sk-") else min(4, len(normalized_plaintext))
        if len(normalized_plaintext) <= prefix_length + 4:
            return f"{normalized_plaintext[:prefix_length]}****"
        return f"{normalized_plaintext[:prefix_length]}****{normalized_plaintext[-4:]}"

    @staticmethod
    def _build_masked_config_payload(config: AICustomModelConfig) -> dict:
        """
        构建带真实脱敏 API Key 的配置返回体
        参数：
            config (AICustomModelConfig): 模型配置对象
        返回：
            dict: 返回前端的配置字典
        """
        payload = config.to_dict(mask_key=False)
        try:
            plaintext = CustomModelService.decrypt_api_key(config.api_key_encrypted)
            payload["api_key_masked"] = CustomModelService._mask_plain_api_key(plaintext)
        except ValueError:
            payload["api_key_masked"] = "****"
        return payload

    @staticmethod
    def encrypt_api_key(plaintext: str) -> str:
        """
        使用 AES-256-GCM 加密 API Key
        参数：
            plaintext (str): 明文 API Key
        返回：
            str: Base64 编码的加密结果（nonce + 密文 + tag 拼接）
        """
        key = CustomModelService._get_encrypt_key()
        aesgcm = AESGCM(key)
        nonce = os.urandom(12)  # GCM 标准 96 位 nonce
        ciphertext = aesgcm.encrypt(nonce, plaintext.encode("utf-8"), None)
        # 拼接 nonce + 密文+tag，Base64 编码后存储
        return base64.b64encode(nonce + ciphertext).decode("utf-8")

    @staticmethod
    def decrypt_api_key(encrypted: str) -> str:
        """
        使用 AES-256-GCM 解密 API Key
        参数：
            encrypted (str): Base64 编码的加密数据
        返回：
            str: 解密后的明文 API Key
        异常：
            ValueError: 解密失败时抛出
        """
        key = CustomModelService._get_encrypt_key()
        aesgcm = AESGCM(key)
        try:
            raw = base64.b64decode(encrypted)
            nonce = raw[:12]
            ciphertext = raw[12:]
            plaintext = aesgcm.decrypt(nonce, ciphertext, None)
            return plaintext.decode("utf-8")
        except Exception as e:
            logger.error(f"API Key 解密失败: {e}")
            raise ValueError("API Key 解密失败，可能密钥已轮换，请重新录入密钥")

    @staticmethod
    async def get_custom_model_list(
        db: AsyncSession,
        owner_user_id: int,
    ) -> List[dict]:
        """
        查询指定用户的自定义模型配置列表
        参数：
            db (AsyncSession): 数据库异步会话
            owner_user_id (int): 归属用户ID
        返回：
            list[dict]: 自定义模型配置列表（API Key 已脱敏）
        """
        result = await db.execute(
            select(AICustomModelConfig).where(
                and_(
                    AICustomModelConfig.owner_user_id == owner_user_id,
                    AICustomModelConfig.del_flag == 0,
                )
            ).order_by(AICustomModelConfig.create_time.desc())
        )
        configs = result.scalars().all()
        return [CustomModelService._build_masked_config_payload(config) for config in configs]

    @staticmethod
    async def create_custom_model(
        db: AsyncSession,
        data: dict,
        owner_user_id: int,
        create_by: str,
    ) -> dict:
        """
        新增自定义模型配置
        参数：
            db (AsyncSession): 数据库异步会话
            data (dict): 请求数据，包含 provider_name、api_protocol、api_base_url、api_key 等字段
            owner_user_id (int): 归属用户ID
            create_by (str): 创建人名称
        返回：
            dict: 包含 config_id 的创建结果
        异常：
            ValueError: 模型标识重复或参数无效
        """
        provider_name = CustomModelService._normalize_required_text(data["provider_name"], "提供商名称")
        model_identifier = CustomModelService._normalize_required_text(data["model_identifier"], "模型标识")
        model_display_name = str(data.get("model_display_name") or model_identifier).strip() or model_identifier
        api_base_url = CustomModelService._normalize_api_base_url(data["api_base_url"])
        api_key = str(data["api_key"] or "").strip()
        if not api_key:
            raise ValueError("API Key 不能为空")

        # 检查同一用户下是否已存在相同模型标识（未删除的）
        existing = await db.execute(
            select(AICustomModelConfig).where(
                and_(
                    AICustomModelConfig.owner_user_id == owner_user_id,
                    AICustomModelConfig.model_identifier == model_identifier,
                    AICustomModelConfig.del_flag == 0,
                )
            )
        )
        if existing.scalar_one_or_none():
            raise ValueError(f"已存在相同模型标识的配置：{model_identifier}")

        # 加密 API Key
        encrypted_key = CustomModelService.encrypt_api_key(api_key)

        # 处理默认模型互斥逻辑
        is_default = 1 if data.get("is_default") else 0
        if is_default:
            await CustomModelService._clear_default_flag(db, owner_user_id)

        config = AICustomModelConfig(
            provider_name=provider_name,
            api_protocol=data["api_protocol"],
            api_base_url=api_base_url,
            api_key_encrypted=encrypted_key,
            model_identifier=model_identifier,
            model_display_name=model_display_name,
            max_context_length=data.get("max_context_length") or 128000,
            is_default=is_default,
            is_active=1,
            owner_user_id=owner_user_id,
            create_by=create_by,
        )
        db.add(config)
        await db.flush()
        await db.commit()
        await db.refresh(config)

        return {"config_id": config.config_id}

    @staticmethod
    async def update_custom_model(
        db: AsyncSession,
        config_id: int,
        data: dict,
        owner_user_id: int,
    ) -> dict:
        """
        更新自定义模型配置
        参数：
            db (AsyncSession): 数据库异步会话
            config_id (int): 配置ID
            data (dict): 要更新的字段数据（api_key 为空字符串时不修改密钥）
            owner_user_id (int): 归属用户ID（用于权限校验）
        返回：
            dict: 更新后的完整配置信息
        异常：
            LookupError: 配置不存在
            PermissionError: 无权操作（owner_user_id 不匹配）
            ValueError: 模型标识冲突
        """
        config = await CustomModelService._get_config_with_permission(db, config_id, owner_user_id)

        # 检查模型标识冲突（若要更新 model_identifier）
        new_identifier = None
        if "model_identifier" in data and data.get("model_identifier") is not None:
            new_identifier = CustomModelService._normalize_required_text(data["model_identifier"], "模型标识")
        if new_identifier and new_identifier != config.model_identifier:
            conflict = await db.execute(
                select(AICustomModelConfig).where(
                    and_(
                        AICustomModelConfig.owner_user_id == owner_user_id,
                        AICustomModelConfig.model_identifier == new_identifier,
                        AICustomModelConfig.del_flag == 0,
                        AICustomModelConfig.config_id != config_id,
                    )
                )
            )
            if conflict.scalar_one_or_none():
                raise ValueError(f"已存在相同模型标识的配置：{new_identifier}")

        # 逐字段更新（仅更新传入的非 None 字段）
        if data.get("provider_name") is not None:
            config.provider_name = CustomModelService._normalize_required_text(data["provider_name"], "提供商名称")
        if data.get("api_protocol") is not None:
            config.api_protocol = data["api_protocol"]
        if data.get("api_base_url") is not None:
            config.api_base_url = CustomModelService._normalize_api_base_url(data["api_base_url"])
        if new_identifier is not None:
            config.model_identifier = new_identifier
        if data.get("model_display_name") is not None:
            normalized_display_name = str(data["model_display_name"] or "").strip()
            config.model_display_name = normalized_display_name or config.model_identifier
        if data.get("max_context_length") is not None:
            config.max_context_length = data["max_context_length"]

        # 处理 API Key 更新（非空字符串才加密更新）
        api_key = data.get("api_key")
        if api_key is not None and api_key.strip():
            config.api_key_encrypted = CustomModelService.encrypt_api_key(api_key)

        # 处理 is_active
        if data.get("is_active") is not None:
            config.is_active = 1 if data["is_active"] else 0

        # 处理默认模型互斥逻辑
        if data.get("is_default") is not None:
            if data["is_default"]:
                await CustomModelService._clear_default_flag(db, owner_user_id)
                config.is_default = 1
            else:
                config.is_default = 0

        await db.flush()
        await db.commit()
        await db.refresh(config)

        return CustomModelService._build_masked_config_payload(config)

    @staticmethod
    async def delete_custom_model(
        db: AsyncSession,
        config_id: int,
        owner_user_id: int,
    ) -> None:
        """
        软删除自定义模型配置
        参数：
            db (AsyncSession): 数据库异步会话
            config_id (int): 配置ID
            owner_user_id (int): 归属用户ID（用于权限校验）
        返回：
            None
        异常：
            LookupError: 配置不存在
            PermissionError: 无权操作
        """
        config = await CustomModelService._get_config_with_permission(db, config_id, owner_user_id)
        config.del_flag = 1
        await db.flush()
        await db.commit()

    @staticmethod
    async def get_user_custom_models_for_available(
        db: AsyncSession,
        owner_user_id: int,
    ) -> List[dict]:
        """
        获取用户的自定义模型列表（用于合并到可用模型接口返回）
        参数：
            db (AsyncSession): 数据库异步会话
            owner_user_id (int): 归属用户ID
        返回：
            list[dict]: 适配模型选择器的统一格式列表
        """
        # [临时兼容] ai_custom_model_config 表不存在或 owner_user_id 字段类型不兼容时降级返回空列表，
        # 保证首屏 models/available 接口不 500。正式修复请依次执行：
        # 1. db_updates/add_custom_model_config_table.sql
        # 2. db_updates/zz_20260417_fix_ai_testcase_owner_user_id_consistency.sql
        try:
            result = await db.execute(
                select(AICustomModelConfig).where(
                    and_(
                        AICustomModelConfig.owner_user_id == owner_user_id,
                        AICustomModelConfig.del_flag == 0,
                        AICustomModelConfig.is_active == 1,
                    )
                ).order_by(AICustomModelConfig.create_time.asc())
            )
            configs = result.scalars().all()
        except (OperationalError, ProgrammingError) as _db_err:
            if not CustomModelService._is_available_models_migration_pending(_db_err):
                raise
            logger.warning(
                "[MIGRATION_PENDING] get_user_custom_models_for_available 降级返回空列表："
                "ai_custom_model_config 表缺失或 owner_user_id 字段类型不兼容，"
                "请依次执行 db_updates/add_custom_model_config_table.sql 和 "
                "db_updates/zz_20260417_fix_ai_testcase_owner_user_id_consistency.sql 完成正式修复。"
                "降级原因：%s",
                _db_err,
            )
            await db.rollback()
            return []
        models = []
        for cfg in configs:
            models.append({
                "model_id": f"custom:{cfg.config_id}",
                "model_name": cfg.model_display_name or cfg.model_identifier,
                "provider": cfg.provider_name,
                "provider_id": f"custom_{cfg.provider_name.lower().replace(' ', '_')}",
                "provider_name": f"{cfg.provider_name} (自定义)",
                "is_default": cfg.is_default == 1,
                "is_custom": True,
                "max_context_length": cfg.max_context_length,
                "context_window": cfg.max_context_length,
                "capabilities": [],
                "input_cost": None,
                "output_cost": None,
            })
        return models

    @staticmethod
    async def _get_config_with_permission(
        db: AsyncSession,
        config_id: int,
        owner_user_id: int,
    ) -> AICustomModelConfig:
        """
        根据 config_id 查询配置并校验归属权限
        参数：
            db (AsyncSession): 数据库异步会话
            config_id (int): 配置ID
            owner_user_id (int): 归属用户ID
        返回：
            AICustomModelConfig: 配置对象
        异常：
            LookupError: 配置不存在
            PermissionError: 当前用户无权操作该配置
        """
        result = await db.execute(
            select(AICustomModelConfig).where(
                and_(
                    AICustomModelConfig.config_id == config_id,
                    AICustomModelConfig.del_flag == 0,
                )
            )
        )
        config = result.scalar_one_or_none()
        if not config:
            raise LookupError(f"模型配置不存在：config_id={config_id}")
        if config.owner_user_id != owner_user_id:
            raise PermissionError("无权操作此模型配置")
        return config

    @staticmethod
    async def _clear_default_flag(
        db: AsyncSession,
        owner_user_id: int,
    ) -> None:
        """
        清除指定用户的所有自定义模型默认标记
        参数：
            db (AsyncSession): 数据库异步会话
            owner_user_id (int): 归属用户ID
        返回：
            None
        """
        await db.execute(
            update(AICustomModelConfig).where(
                and_(
                    AICustomModelConfig.owner_user_id == owner_user_id,
                    AICustomModelConfig.del_flag == 0,
                    AICustomModelConfig.is_default == 1,
                )
            ).values(is_default=0)
        )
