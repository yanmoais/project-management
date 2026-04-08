-- 成员变更（转单）日志表
-- 记录需求/子需求/子任务的成员角色变更历史，用于转单追溯
CREATE TABLE IF NOT EXISTS pm_member_change_log (
    log_id          BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '日志ID',
    entity_type     VARCHAR(30)  NOT NULL COMMENT '实体类型：requirement / sub_requirement / task',
    entity_id       BIGINT       NOT NULL COMMENT '实体ID（需求ID / 子需求ID / 任务ID）',
    field_name      VARCHAR(30)  NOT NULL COMMENT '变更字段名：assignee_id / developer_id / tester_id',
    field_label     VARCHAR(30)  NOT NULL COMMENT '变更字段中文名：负责人 / 开发人员 / 测试人员',
    old_user_id     BIGINT       NULL     COMMENT '变更前用户ID（首次分配时为 NULL）',
    old_user_name   VARCHAR(64)  NULL     COMMENT '变更前用户昵称（冗余）',
    new_user_id     BIGINT       NOT NULL COMMENT '变更后用户ID',
    new_user_name   VARCHAR(64)  NOT NULL COMMENT '变更后用户昵称（冗余）',
    operator_id     BIGINT       NOT NULL COMMENT '操作人ID',
    operator_name   VARCHAR(64)  NOT NULL COMMENT '操作人昵称',
    remark          VARCHAR(500) NULL     COMMENT '转单说明',
    operate_time    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '操作时间',
    KEY idx_entity (entity_type, entity_id),
    KEY idx_operator (operator_id),
    KEY idx_time (operate_time)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='成员变更（转单）日志表';
