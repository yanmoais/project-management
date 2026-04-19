-- 功能：AI 测试用例平台 v5 LangGraph 全量替代相关数据库追加设计
-- 创建时间：2026-04-11
-- 说明：仅做追加，不修改历史 SQL；业务 MySQL 仅承接业务态与审计表，
--       LangGraph Checkpoint 内部表由 SQLite / PostgreSQL Saver 自行管理

ALTER TABLE `ai_generation_session`
  ADD COLUMN `langgraph_thread_id` VARCHAR(128) DEFAULT NULL COMMENT 'LangGraph 线程ID' AFTER `dify_conversation_id`,
  ADD COLUMN `current_phase` VARCHAR(32) DEFAULT NULL COMMENT '当前执行阶段' AFTER `status`,
  ADD COLUMN `quality_review_json` JSON DEFAULT NULL COMMENT '质量评审结果' AFTER `generated_cases_json`,
  ADD COLUMN `automation_results_json` JSON DEFAULT NULL COMMENT '自动化执行结果' AFTER `quality_review_json`,
  ADD COLUMN `context_budget_json` JSON DEFAULT NULL COMMENT '上下文预算信息' AFTER `automation_results_json`,
  ADD COLUMN `compact_memory_json` JSON DEFAULT NULL COMMENT '压缩记忆摘要' AFTER `context_budget_json`,
  ADD COLUMN `artifact_count` INT DEFAULT 0 COMMENT '关联产物数量' AFTER `compact_memory_json`;

ALTER TABLE `ai_generation_session`
  ADD UNIQUE INDEX `idx_langgraph_thread_id` (`langgraph_thread_id`);

ALTER TABLE `ai_knowledge_document`
  ADD COLUMN `vector_collection_name` VARCHAR(128) DEFAULT NULL COMMENT '向量集合名称' AFTER `dify_document_id`,
  ADD COLUMN `vector_document_id` VARCHAR(128) DEFAULT NULL COMMENT '向量文档ID' AFTER `vector_collection_name`;

CREATE TABLE IF NOT EXISTS `ai_agent_task` (
  `task_id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '子任务主键',
  `session_id` BIGINT NOT NULL COMMENT '关联主会话ID',
  `parent_task_id` BIGINT DEFAULT NULL COMMENT '父任务ID',
  `task_type` VARCHAR(32) NOT NULL COMMENT '任务类型',
  `target_agent` VARCHAR(64) NOT NULL COMMENT '目标Agent名称',
  `status` VARCHAR(16) NOT NULL DEFAULT 'pending' COMMENT '任务状态 pending/running/completed/failed/degraded',
  `input_summary` TEXT DEFAULT NULL COMMENT '输入摘要',
  `output_summary` TEXT DEFAULT NULL COMMENT '输出摘要',
  `handoff_packet_json` JSON DEFAULT NULL COMMENT '交接包内容',
  `retry_count` INT NOT NULL DEFAULT 0 COMMENT '重试次数',
  `error_message` TEXT DEFAULT NULL COMMENT '错误信息',
  `create_time` DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `update_time` DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`task_id`),
  KEY `idx_session_id` (`session_id`),
  KEY `idx_parent_task_id` (`parent_task_id`),
  KEY `idx_task_type` (`task_type`),
  KEY `idx_target_agent` (`target_agent`),
  KEY `idx_status` (`status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='子Agent任务表';

CREATE TABLE IF NOT EXISTS `ai_agent_artifact` (
  `artifact_id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '产物主键',
  `task_id` BIGINT NOT NULL COMMENT '关联子任务ID',
  `session_id` BIGINT NOT NULL COMMENT '关联主会话ID',
  `artifact_type` VARCHAR(32) NOT NULL COMMENT '产物类型',
  `artifact_path` VARCHAR(512) NOT NULL COMMENT '产物路径',
  `artifact_title` VARCHAR(128) DEFAULT NULL COMMENT '产物标题',
  `artifact_summary` VARCHAR(500) DEFAULT NULL COMMENT '产物摘要',
  `create_time` DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`artifact_id`),
  KEY `idx_task_id` (`task_id`),
  KEY `idx_session_id` (`session_id`),
  KEY `idx_artifact_type` (`artifact_type`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='子Agent产物索引表';

CREATE TABLE IF NOT EXISTS `ai_context_snapshot` (
  `snapshot_id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '快照主键',
  `session_id` BIGINT NOT NULL COMMENT '关联会话ID',
  `phase` VARCHAR(32) NOT NULL COMMENT '所属阶段',
  `summary_text` TEXT NOT NULL COMMENT '压缩摘要',
  `source_refs_json` JSON DEFAULT NULL COMMENT '引用来源',
  `token_estimate` INT DEFAULT 0 COMMENT '估算Token体积',
  `create_time` DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`snapshot_id`),
  KEY `idx_session_id` (`session_id`),
  KEY `idx_phase` (`phase`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='上下文快照表';

CREATE TABLE IF NOT EXISTS `ai_automation_result` (
  `result_id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '结果主键',
  `session_id` BIGINT NOT NULL COMMENT '关联主会话ID',
  `case_id` BIGINT DEFAULT NULL COMMENT '关联用例ID',
  `case_name` VARCHAR(255) NOT NULL COMMENT '用例名称',
  `execute_type` VARCHAR(16) NOT NULL COMMENT '执行类型 ui/api',
  `execute_status` VARCHAR(16) NOT NULL COMMENT '执行状态 passed/failed/error',
  `result_summary` TEXT DEFAULT NULL COMMENT '执行摘要',
  `evidence_json` JSON DEFAULT NULL COMMENT '执行证据',
  `create_time` DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`result_id`),
  KEY `idx_session_id` (`session_id`),
  KEY `idx_case_id` (`case_id`),
  KEY `idx_execute_status` (`execute_status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='自动化执行结果表';

CREATE TABLE IF NOT EXISTS `ai_personalization_log` (
  `log_id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '日志主键',
  `user_id` VARCHAR(64) NOT NULL COMMENT '用户标识',
  `session_id` BIGINT NOT NULL COMMENT '关联会话ID',
  `action_type` VARCHAR(32) NOT NULL COMMENT '操作类型',
  `original_data` JSON DEFAULT NULL COMMENT 'AI 原始数据',
  `modified_data` JSON DEFAULT NULL COMMENT '用户修改后数据',
  `preference_summary` TEXT DEFAULT NULL COMMENT '偏好摘要',
  `create_time` DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`log_id`),
  KEY `idx_user_id` (`user_id`),
  KEY `idx_session_id` (`session_id`),
  KEY `idx_action_type` (`action_type`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='个性化学习日志表';

CREATE TABLE IF NOT EXISTS `ai_rag_retrieval_log` (
  `log_id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '日志主键',
  `session_id` BIGINT NOT NULL COMMENT '关联会话ID',
  `phase` VARCHAR(32) NOT NULL COMMENT '所属阶段',
  `retrieval_source` VARCHAR(32) NOT NULL COMMENT '检索来源',
  `doc_refs_json` JSON DEFAULT NULL COMMENT '命中文档引用',
  `filter_json` JSON DEFAULT NULL COMMENT '过滤条件',
  `hit_count` INT DEFAULT 0 COMMENT '命中数量',
  `create_time` DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`log_id`),
  KEY `idx_session_id` (`session_id`),
  KEY `idx_phase` (`phase`),
  KEY `idx_retrieval_source` (`retrieval_source`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='RAG检索审计表';

CREATE TABLE IF NOT EXISTS `ai_generation_quality_log` (
  `log_id` BIGINT NOT NULL AUTO_INCREMENT COMMENT '日志主键',
  `session_id` BIGINT NOT NULL COMMENT '关联会话ID',
  `round_no` INT NOT NULL DEFAULT 1 COMMENT '评审轮次',
  `score` INT NOT NULL DEFAULT 0 COMMENT '质量得分',
  `issues_json` JSON DEFAULT NULL COMMENT '问题列表',
  `suggestion` TEXT DEFAULT NULL COMMENT '优化建议',
  `create_time` DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`log_id`),
  KEY `idx_session_id` (`session_id`),
  KEY `idx_round_no` (`round_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='质量评审历史表';