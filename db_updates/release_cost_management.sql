-- ================================================================
-- 发版计划与成本管理模块 DDL
-- 创建时间：2026-03-23
-- 说明：本文件为追加模式，禁止修改或删除历史 SQL
-- ================================================================

USE project_management_platform;

-- ----------------------------------------------------------------
-- 表1：发版计划主表 (pm_release_plan)
-- 说明：存储版本的完整基本信息，是版本管理的核心实体
-- ----------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `pm_release_plan` (
    `release_id`        BIGINT          NOT NULL AUTO_INCREMENT COMMENT '发版计划ID（主键）',
    `release_no`        VARCHAR(50)     NOT NULL COMMENT '发版号，如 v1.0.0、v2.3.1-hotfix',
    `release_name`      VARCHAR(200)    NOT NULL COMMENT '版本名称，如【用户中心2.0迭代】',
    `project_id`        BIGINT          NOT NULL COMMENT '所属项目ID，关联 pm_project.project_id',
    `space_id`          BIGINT          NULL COMMENT '所属项目空间ID，关联 project_space.id',
    `release_type`      VARCHAR(20)     NOT NULL DEFAULT 'minor' COMMENT '发版类型：major(大版本)/minor(小版本)/patch(补丁)/hotfix(紧急修复)',
    `status`            VARCHAR(30)     NOT NULL DEFAULT 'draft' COMMENT '版本状态：draft/scheduled/in_progress/released/rolled_back/re_planning/cancelled/archived',
    `planned_date`      DATE            NULL COMMENT '计划发版日期',
    `actual_date`       DATETIME        NULL COMMENT '实际发版时间（精确到分钟）',
    `environment`       VARCHAR(100)    NULL COMMENT '发布环境，如 production/staging/UAT，可逗号分隔多环境',
    `owner_id`          BIGINT          NULL COMMENT '版本负责人ID，关联 sys_user.user_id',
    `release_note`      TEXT            NULL COMMENT '发版说明/更新日志（Markdown格式）',
    `risk_assessment`   TEXT            NULL COMMENT '发版风险评估（JSON格式，存储风险点列表）',
    `rollback_plan`     TEXT            NULL COMMENT '预置回滚方案描述',
    `is_hotfix`         TINYINT(1)      NOT NULL DEFAULT 0 COMMENT '是否为紧急热修复版本：0-否，1-是',
    `req_count`         INT             NOT NULL DEFAULT 0 COMMENT '关联需求总数（冗余字段，提升查询性能）',
    `completed_req_count` INT           NOT NULL DEFAULT 0 COMMENT '已完成需求数（冗余字段）',
    `defect_count`      INT             NOT NULL DEFAULT 0 COMMENT '关联缺陷总数（冗余字段）',
    `total_work_hours`  DECIMAL(10, 2)  NOT NULL DEFAULT 0.00 COMMENT '版本总投入工时（小时，冗余字段）',
    `create_by`         VARCHAR(64)     NULL COMMENT '创建人用户名',
    `create_time`       DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `update_by`         VARCHAR(64)     NULL COMMENT '最后修改人用户名',
    `update_time`       DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '最后修改时间',
    `del_flag`          TINYINT(1)      NOT NULL DEFAULT 0 COMMENT '逻辑删除标志：0-正常，1-已删除',
    PRIMARY KEY (`release_id`),
    INDEX `idx_project_id` (`project_id`),
    INDEX `idx_space_id` (`space_id`),
    INDEX `idx_status` (`status`),
    INDEX `idx_planned_date` (`planned_date`),
    UNIQUE INDEX `uq_project_release_no` (`project_id`, `release_no`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='发版计划主表';


-- ----------------------------------------------------------------
-- 表2：版本需求关联表 (pm_release_requirement)
-- 说明：记录某个版本与需求/子需求的多对多关系及其在版本中的状态
-- ----------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `pm_release_requirement` (
    `id`                BIGINT          NOT NULL AUTO_INCREMENT COMMENT '关联记录ID（主键）',
    `release_id`        BIGINT          NOT NULL COMMENT '关联的发版计划ID，关联 pm_release_plan.release_id',
    `req_id`            BIGINT          NULL COMMENT '关联的父需求ID，关联 pm_requirement.req_id（二者必填其一）',
    `sub_req_id`        BIGINT          NULL COMMENT '关联的子需求ID，关联 pm_sub_requirement.sub_req_id（二者必填其一）',
    `req_type`          VARCHAR(20)     NOT NULL DEFAULT 'requirement' COMMENT '关联类型：requirement(父需求)/sub_requirement(子需求)',
    `inclusion_status`  VARCHAR(20)     NOT NULL DEFAULT 'included' COMMENT '纳入状态：included(已纳入)/excluded(已剔除)/pending(待确认)',
    `is_rollback_needed` TINYINT(1)     NOT NULL DEFAULT 0 COMMENT '是否需要回滚此需求：0-不需要，1-需要',
    `rollback_reason`   VARCHAR(500)    NULL COMMENT '该需求回滚原因（针对部分回滚场景）',
    `priority_in_release` VARCHAR(20)   NOT NULL DEFAULT 'normal' COMMENT '在本版本中的优先级：critical(必须)/high(高)/normal(普通)/low(可推迟)',
    `remark`            VARCHAR(500)    NULL COMMENT '备注',
    `create_by`         VARCHAR(64)     NULL COMMENT '操作人用户名',
    `create_time`       DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '关联创建时间',
    `update_by`         VARCHAR(64)     NULL COMMENT '最后修改人用户名',
    `update_time`       DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '最后修改时间',
    PRIMARY KEY (`id`),
    INDEX `idx_release_id` (`release_id`),
    INDEX `idx_req_id` (`req_id`),
    INDEX `idx_sub_req_id` (`sub_req_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='版本与需求关联表';


-- ----------------------------------------------------------------
-- 表3：回滚记录表 (pm_release_rollback)
-- 说明：每次回滚操作的完整记录，支持追溯和审计
-- ----------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `pm_release_rollback` (
    `rollback_id`           BIGINT          NOT NULL AUTO_INCREMENT COMMENT '回滚记录ID（主键）',
    `release_id`            BIGINT          NOT NULL COMMENT '被回滚的版本ID，关联 pm_release_plan.release_id',
    `rollback_type`         VARCHAR(30)     NOT NULL DEFAULT 'full_rollback' COMMENT '回滚类型：full_rollback(全量回滚)/partial_rollback(部分回滚)',
    `rollback_to_release_id` BIGINT         NULL COMMENT '回滚到的目标版本ID（回滚基线，关联 pm_release_plan.release_id）',
    `rollback_reason`       TEXT            NOT NULL COMMENT '回滚原因（必填）',
    `rollback_scope`        TEXT            NULL COMMENT '部分回滚时的范围（JSON数组，存储 req_id 或 sub_req_id 列表）',
    `impact_assessment`     TEXT            NULL COMMENT '回滚影响评估（Markdown/文本）',
    `rollback_operator_id`  BIGINT          NOT NULL COMMENT '执行回滚操作的用户ID，关联 sys_user.user_id',
    `rollback_time`         DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '回滚执行时间',
    `status`                VARCHAR(20)     NOT NULL DEFAULT 'completed' COMMENT '回滚执行状态：pending(待执行)/in_progress(执行中)/completed(已完成)/failed(失败)',
    `new_release_id`        BIGINT          NULL COMMENT '回滚后重新规划的新版本ID（关联 pm_release_plan.release_id，回滚后续处理用）',
    `remark`                VARCHAR(500)    NULL COMMENT '补充说明',
    `create_time`           DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '记录创建时间',
    PRIMARY KEY (`rollback_id`),
    INDEX `idx_release_id` (`release_id`),
    INDEX `idx_rollback_operator_id` (`rollback_operator_id`),
    INDEX `idx_rollback_time` (`rollback_time`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='版本回滚记录表';


-- ----------------------------------------------------------------
-- 表4：版本状态变更日志表 (pm_release_status_log)
-- 说明：记录版本每一次状态流转的完整日志，实现生命周期可追溯
-- ----------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `pm_release_status_log` (
    `log_id`            BIGINT          NOT NULL AUTO_INCREMENT COMMENT '日志ID（主键）',
    `release_id`        BIGINT          NOT NULL COMMENT '关联的版本ID，关联 pm_release_plan.release_id',
    `from_status`       VARCHAR(30)     NULL COMMENT '变更前状态（初次创建时为NULL）',
    `to_status`         VARCHAR(30)     NOT NULL COMMENT '变更后状态',
    `operator_id`       BIGINT          NOT NULL COMMENT '操作人ID，关联 sys_user.user_id',
    `operator_name`     VARCHAR(64)     NULL COMMENT '操作人昵称（冗余，防止用户数据变更影响日志）',
    `operate_time`      DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '操作时间',
    `remark`            VARCHAR(500)    NULL COMMENT '操作备注/原因',
    `extra_data`        TEXT            NULL COMMENT '扩展数据（JSON，如回滚记录ID、关联版本ID等）',
    PRIMARY KEY (`log_id`),
    INDEX `idx_release_id` (`release_id`),
    INDEX `idx_operate_time` (`operate_time`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='版本状态变更日志表';


-- ----------------------------------------------------------------
-- 表5：工时记录表 (pm_worklog)
-- 说明：记录人力投入工时，支持两种来源：
--       manual（人工填报）和 auto_xxx（系统从各模块时间字段自动推算）
--       核心指标为人力投入（工时/人天），不涉及任何金额
-- ----------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `pm_worklog` (
    `worklog_id`        BIGINT          NOT NULL AUTO_INCREMENT COMMENT '工时记录ID（主键）',
    `project_id`        BIGINT          NOT NULL COMMENT '所属项目ID，关联 pm_project.project_id',
    `space_id`          BIGINT          NULL COMMENT '所属项目空间ID，冗余字段加速查询',
    `release_id`        BIGINT          NULL COMMENT '关联发版计划ID（可选，关联 pm_release_plan.release_id）',
    `req_id`            BIGINT          NULL COMMENT '关联父需求ID（可选，关联 pm_requirement.req_id）',
    `sub_req_id`        BIGINT          NULL COMMENT '关联子需求ID（可选，关联 pm_sub_requirement.sub_req_id）',
    `task_id`           BIGINT          NULL COMMENT '关联子任务ID（可选，关联 pm_task.task_id）',
    `defect_id`         BIGINT          NULL COMMENT '关联缺陷ID（可选，关联 pm_defect.defect_id）',
    `test_plan_id`      BIGINT          NULL COMMENT '关联测试计划ID（可选，关联 test_plan.plan_id）',
    `test_case_id`      BIGINT          NULL COMMENT '关联测试用例ID（可选，关联 test_case.case_id，待后续扩展）',
    `user_id`           BIGINT          NOT NULL COMMENT '工时归属人（填报人或被推算成员）ID，关联 sys_user.user_id',
    `work_date`         DATE            NOT NULL COMMENT '工作日期（手动填报时为填报日期，自动推算时为工期开始日）',
    `work_hours`        DECIMAL(5, 2)   NULL COMMENT '工时（小时）；手动填报时必填，自动推算时由系统计算后回填',
    `work_days`         DECIMAL(5, 2)   NULL COMMENT '工期（工作日天数）；自动推算时填写，手动填报时可为空',
    `source_type`       VARCHAR(30)     NOT NULL DEFAULT 'manual' COMMENT '工时来源类型：manual(手动填报)/auto_req(需求推算)/auto_sub_req(子需求推算)/auto_task(任务推算)/auto_defect(缺陷推算)/auto_test_plan(测试计划推算)/auto_test_case(测试用例推算，待扩展)',
    `source_id`         BIGINT          NULL COMMENT '来源对象ID（source_type非manual时，记录对应模块记录的主键ID）',
    `work_type`         VARCHAR(30)     NOT NULL DEFAULT 'development' COMMENT '工时类型：development(开发)/testing(测试)/design(设计)/review(评审)/meeting(会议)/bug_fix(缺陷修复)/other(其他)',
    `work_content`      VARCHAR(500)    NULL COMMENT '工作内容描述（手动填报时填写，自动推算时系统生成摘要）',
    `status`            VARCHAR(20)     NOT NULL DEFAULT 'submitted' COMMENT '工时状态：submitted(已提交)/approved(已确认)/rejected(已驳回)；自动推算的默认为 approved',
    `reviewer_id`       BIGINT          NULL COMMENT '确认人ID，关联 sys_user.user_id',
    `review_time`       DATETIME        NULL COMMENT '确认时间',
    `review_remark`     VARCHAR(500)    NULL COMMENT '确认备注',
    `is_auto`           TINYINT(1)      NOT NULL DEFAULT 0 COMMENT '是否为系统自动推算：0-手动填报，1-系统推算',
    `create_by`         VARCHAR(64)     NULL COMMENT '创建人用户名',
    `create_time`       DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `update_by`         VARCHAR(64)     NULL COMMENT '最后修改人用户名',
    `update_time`       DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '最后修改时间',
    `del_flag`          TINYINT(1)      NOT NULL DEFAULT 0 COMMENT '逻辑删除标志：0-正常，1-已删除',
    PRIMARY KEY (`worklog_id`),
    INDEX `idx_project_id` (`project_id`),
    INDEX `idx_release_id` (`release_id`),
    INDEX `idx_user_id` (`user_id`),
    INDEX `idx_work_date` (`work_date`),
    INDEX `idx_req_id` (`req_id`),
    INDEX `idx_sub_req_id` (`sub_req_id`),
    INDEX `idx_task_id` (`task_id`),
    INDEX `idx_defect_id` (`defect_id`),
    INDEX `idx_test_plan_id` (`test_plan_id`),
    INDEX `idx_source` (`source_type`, `source_id`),
    INDEX `idx_project_date` (`project_id`, `work_date`),
    INDEX `idx_user_date` (`user_id`, `work_date`),
    INDEX `idx_release_user` (`release_id`, `user_id`),
    INDEX `idx_user_project_date` (`user_id`, `project_id`, `work_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='工时记录表（支持手动填报和系统自动推算，纯人力投入指标）';


-- ----------------------------------------------------------------
-- 表6：项目成员人力配置表 (pm_project_member_config)
-- 说明：记录项目参与成员的角色及计划投入率，用于人力分析和投入偏差预警
--       本表不含任何金额字段，仅关注人力资源分配维度
-- ----------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `pm_project_member_config` (
    `config_id`         BIGINT          NOT NULL AUTO_INCREMENT COMMENT '配置ID（主键）',
    `project_id`        BIGINT          NOT NULL COMMENT '所属项目ID，关联 pm_project.project_id',
    `user_id`           BIGINT          NOT NULL COMMENT '成员用户ID，关联 sys_user.user_id',
    `role_type`         VARCHAR(30)     NOT NULL DEFAULT 'developer' COMMENT '成员角色类型：pm(产品经理)/developer(开发)/tester(测试)/designer(设计)/devops(运维)/other(其他)',
    `plan_involvement`  DECIMAL(5, 2)   NOT NULL DEFAULT 100.00 COMMENT '计划投入率（%），该成员预计在此项目投入的工时占比，如 50 表示半时投入',
    `join_date`         DATE            NULL COMMENT '加入项目日期（NULL 表示项目启动即加入）',
    `leave_date`        DATE            NULL COMMENT '离开项目日期（NULL 表示持续参与中）',
    `remark`            VARCHAR(200)    NULL COMMENT '补充说明',
    `create_by`         VARCHAR(64)     NULL COMMENT '创建人用户名',
    `create_time`       DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `update_by`         VARCHAR(64)     NULL COMMENT '最后修改人用户名',
    `update_time`       DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '最后修改时间',
    `del_flag`          TINYINT(1)      NOT NULL DEFAULT 0 COMMENT '逻辑删除标志：0-正常，1-已删除',
    PRIMARY KEY (`config_id`),
    INDEX `idx_project_id` (`project_id`),
    INDEX `idx_user_id` (`user_id`),
    INDEX `idx_join_date` (`join_date`),
    UNIQUE INDEX `uq_project_user` (`project_id`, `user_id`, `del_flag`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='项目成员人力配置表（角色+计划投入率，纯人力维度，无金额字段）';


-- ----------------------------------------------------------------
-- 表7：人力投入快照表 (pm_effort_snapshot)
-- 说明：定期对人力投入数据进行快照，用于历史工时趋势对比和周期分析
--       以工时（小时）和人天为核心指标，不含任何金额数据
-- ----------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `pm_effort_snapshot` (
    `snapshot_id`       BIGINT          NOT NULL AUTO_INCREMENT COMMENT '快照ID（主键）',
    `snapshot_type`     VARCHAR(20)     NOT NULL DEFAULT 'project' COMMENT '快照维度：project(项目级)/release(版本级)',
    `project_id`        BIGINT          NOT NULL COMMENT '所属项目ID，关联 pm_project.project_id',
    `release_id`        BIGINT          NULL COMMENT '版本ID（snapshot_type=release时填写，关联 pm_release_plan.release_id）',
    `snapshot_date`     DATE            NOT NULL COMMENT '快照生成日期',
    `total_hours`       DECIMAL(10, 2)  NOT NULL DEFAULT 0.00 COMMENT '截至快照日期的累计工时（小时）',
    `total_man_days`    DECIMAL(10, 2)  NOT NULL DEFAULT 0.00 COMMENT '截至快照日期的累计人天数（以8小时/天换算）',
    `member_count`      INT             NOT NULL DEFAULT 0 COMMENT '参与人员数量（去重后的唯一人数）',
    `auto_hours`        DECIMAL(10, 2)  NOT NULL DEFAULT 0.00 COMMENT '其中系统自动推算的工时（小时）',
    `manual_hours`      DECIMAL(10, 2)  NOT NULL DEFAULT 0.00 COMMENT '其中手动填报的工时（小时）',
    `snapshot_detail`   TEXT            NULL COMMENT '详细快照数据（JSON格式）：含成员工时分布、模块类型工时分布、各版本占比等',
    `create_time`       DATETIME        NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '快照生成时间',
    PRIMARY KEY (`snapshot_id`),
    INDEX `idx_project_id` (`project_id`),
    INDEX `idx_release_id` (`release_id`),
    INDEX `idx_snapshot_date` (`snapshot_date`),
    UNIQUE INDEX `uq_snapshot` (`snapshot_type`, `project_id`, `release_id`, `snapshot_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='人力投入快照表（周期性存档工时数据，用于趋势分析，无金额字段）';
