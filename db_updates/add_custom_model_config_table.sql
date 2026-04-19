-- ============================================================
-- 自定义模型配置表（M-02 模块）
-- 用于持久化用户自定义的 LLM 模型配置，支持多协议接入
-- 创建日期：2026-04-17
-- ============================================================

CREATE TABLE IF NOT EXISTS `ai_custom_model_config` (
    `config_id`           BIGINT        NOT NULL AUTO_INCREMENT COMMENT '配置主键',
    `provider_name`       VARCHAR(64)   NOT NULL                COMMENT '提供商名称（如 OpenAI、Azure、Anthropic）',
    `api_protocol`        VARCHAR(32)   NOT NULL DEFAULT 'openai_compatible' COMMENT 'API 协议类型：openai_compatible / azure / anthropic / custom',
    `api_base_url`        VARCHAR(512)  NOT NULL                COMMENT 'API 基础地址',
    `api_key_encrypted`   VARCHAR(512)  NOT NULL                COMMENT '加密后的 API Key（AES-256-GCM）',
    `model_identifier`    VARCHAR(128)  NOT NULL                COMMENT '模型标识（如 gpt-4o、claude-3.5-sonnet）',
    `model_display_name`  VARCHAR(128)  DEFAULT NULL            COMMENT '模型显示名（缺省等于 model_identifier）',
    `max_context_length`  INT           NOT NULL DEFAULT 128000 COMMENT '最大上下文 token 数',
    `is_default`          TINYINT       NOT NULL DEFAULT 0      COMMENT '是否默认模型 0-否 1-是',
    `is_active`           TINYINT       NOT NULL DEFAULT 1      COMMENT '是否启用 0-停用 1-启用',
    `owner_user_id`       INT           NOT NULL                COMMENT '归属用户ID（权限隔离主键）',
    `create_by`           VARCHAR(64)   DEFAULT NULL            COMMENT '创建人（展示用）',
    `create_time`         DATETIME      DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `update_time`         DATETIME      DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    `del_flag`            INT           NOT NULL DEFAULT 0      COMMENT '删除标记 0-正常 1-删除',
    PRIMARY KEY (`config_id`),
    UNIQUE KEY `uk_user_model` (`owner_user_id`, `model_identifier`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户自定义模型配置表';
