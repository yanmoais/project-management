-- AI 测试用例生成平台 — 数据库表结构
-- 版本：v1.0
-- 日期：2026-03-31
-- 说明：新建 3 张表，用于 AI 测试用例生成功能

-- 表1：AI 生成会话表
CREATE TABLE IF NOT EXISTS `ai_generation_session` (
    `session_id` BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '会话主键',
    `session_code` VARCHAR(64) NOT NULL COMMENT '会话编号',
    `project_id` BIGINT NOT NULL COMMENT '关联项目ID',
    `dify_conversation_id` VARCHAR(128) DEFAULT NULL COMMENT 'Dify 会话ID',
    `status` VARCHAR(32) NOT NULL DEFAULT 'init' COMMENT '状态：init|extracting|reviewing|generating|completed|failed',
    `trigger_type` VARCHAR(32) NOT NULL DEFAULT 'manual' COMMENT '触发方式：manual|auto',
    `context_config` JSON DEFAULT NULL COMMENT '上下文配置（关联的需求/缺陷/用例ID等）',
    `test_points_json` JSON DEFAULT NULL COMMENT '提取的测试点列表（阶段1结果）',
    `confirmed_points_json` JSON DEFAULT NULL COMMENT '用户确认后的测试点列表',
    `generated_cases_json` JSON DEFAULT NULL COMMENT '生成的用例结果（阶段2结果）',
    `model_name` VARCHAR(64) DEFAULT NULL COMMENT '使用的模型名称',
    `total_tokens` INT DEFAULT 0 COMMENT '总消耗 Token 数',
    `create_by` VARCHAR(64) DEFAULT NULL COMMENT '创建人',
    `create_time` DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `update_time` DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    `del_flag` TINYINT DEFAULT 0 COMMENT '删除标记 0-正常 1-删除',
    UNIQUE KEY `uk_session_code` (`session_code`),
    KEY `idx_project_id` (`project_id`),
    KEY `idx_create_by` (`create_by`),
    KEY `idx_status` (`status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='AI测试用例生成会话表';

-- 表2：AI 生成测试点表
CREATE TABLE IF NOT EXISTS `ai_generation_test_point` (
    `point_id` BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '测试点主键',
    `session_id` BIGINT NOT NULL COMMENT '关联会话ID',
    `point_code` VARCHAR(32) NOT NULL COMMENT '测试点编号（如 TP-001）',
    `category` VARCHAR(32) NOT NULL COMMENT '分类：功能测试|接口测试|边界测试|异常测试|业务流程测试',
    `name` VARCHAR(256) NOT NULL COMMENT '测试点名称',
    `description` TEXT DEFAULT NULL COMMENT '测试点详细描述',
    `source` VARCHAR(256) DEFAULT NULL COMMENT '来源标注（需求编号/接口/缺陷编号）',
    `priority` VARCHAR(8) DEFAULT 'P1' COMMENT '优先级：P0|P1|P2',
    `scenarios` JSON DEFAULT NULL COMMENT '测试场景列表',
    `is_confirmed` TINYINT DEFAULT 0 COMMENT '是否已确认 0-未确认 1-已确认 2-已删除',
    `is_manual` TINYINT DEFAULT 0 COMMENT '是否手动添加 0-AI生成 1-手动添加',
    `create_time` DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `update_time` DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    KEY `idx_session_id` (`session_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='AI生成测试点表';

-- 表3：AI 知识库文档管理表
CREATE TABLE IF NOT EXISTS `ai_knowledge_document` (
    `doc_id` BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '文档主键',
    `project_id` BIGINT NOT NULL COMMENT '关联项目ID',
    `doc_name` VARCHAR(256) NOT NULL COMMENT '文档名称',
    `doc_type` VARCHAR(32) NOT NULL COMMENT '文档类型：requirement|api_doc|test_case|defect|manual',
    `file_path` VARCHAR(512) DEFAULT NULL COMMENT '原始文件路径',
    `file_size` BIGINT DEFAULT 0 COMMENT '文件大小（字节）',
    `dify_dataset_id` VARCHAR(128) DEFAULT NULL COMMENT 'Dify 知识库数据集ID',
    `dify_document_id` VARCHAR(128) DEFAULT NULL COMMENT 'Dify 文档ID',
    `sync_status` VARCHAR(32) DEFAULT 'pending' COMMENT '同步状态：pending|syncing|synced|failed',
    `sync_time` DATETIME DEFAULT NULL COMMENT '最近同步时间',
    `metadata` JSON DEFAULT NULL COMMENT '元数据（模块、标签等）',
    `create_by` VARCHAR(64) DEFAULT NULL COMMENT '上传人',
    `create_time` DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `update_time` DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    `del_flag` TINYINT DEFAULT 0 COMMENT '删除标记 0-正常 1-删除',
    KEY `idx_project_id` (`project_id`),
    KEY `idx_doc_type` (`doc_type`),
    KEY `idx_sync_status` (`sync_status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='AI知识库文档管理表';
