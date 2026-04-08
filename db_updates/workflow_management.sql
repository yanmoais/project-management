-- =====================================================
-- 工作流管理模块数据库表 —— 全量建表脚本
-- 日期：2026-03-26
-- 说明：工作流引擎核心表，支持动态节点、分支并行、角色注入
-- =====================================================

-- ---------------------------------------------------
-- 1. 工作流定义表
-- 存储工作流的基本信息和归属关系（项目空间级/项目级）
-- ---------------------------------------------------
CREATE TABLE IF NOT EXISTS wf_workflow_definition (
    workflow_id         BIGINT          AUTO_INCREMENT  COMMENT '工作流ID（主键）',
    workflow_name       VARCHAR(100)    NOT NULL        COMMENT '工作流名称',
    workflow_desc       VARCHAR(500)                    COMMENT '工作流描述',
    entity_type         VARCHAR(50)     NOT NULL        COMMENT '适用实体类型：requirement（父需求）/ defect（缺陷）',
    scope_type          VARCHAR(20)     NOT NULL        COMMENT '作用域类型：system（系统预设）/ space（项目空间级）/ project（项目级）',
    space_id            BIGINT                          COMMENT '所属项目空间ID（scope_type=space/project时必填）',
    project_id          BIGINT                          COMMENT '所属项目ID（scope_type=project时必填）',
    template_id         BIGINT                          COMMENT '来源模板ID（从模板创建时记录）',
    is_active           TINYINT         DEFAULT 1       COMMENT '是否启用：1=启用, 0=禁用',
    version             INT             DEFAULT 1       COMMENT '工作流版本号',
    del_flag            INT             DEFAULT 0       COMMENT '逻辑删除：0=正常, 1=已删除',
    create_by           VARCHAR(64)                     COMMENT '创建人',
    create_time         DATETIME        DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    update_by           VARCHAR(64)                     COMMENT '更新人',
    update_time         DATETIME        DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (workflow_id),
    KEY idx_space_entity (space_id, entity_type, del_flag),
    KEY idx_project_entity (project_id, entity_type, del_flag),
    KEY idx_scope_type (scope_type, is_active, del_flag)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='工作流定义表';


-- ---------------------------------------------------
-- 2. 工作流节点表
-- 存储工作流中的每个状态节点，支持串行节点和分支节点
-- ---------------------------------------------------
CREATE TABLE IF NOT EXISTS wf_workflow_node (
    node_id             BIGINT          AUTO_INCREMENT  COMMENT '节点ID（主键）',
    workflow_id         BIGINT          NOT NULL        COMMENT '所属工作流ID',
    node_key            VARCHAR(50)     NOT NULL        COMMENT '节点标识（英文，如 draft / custom_review_1）',
    node_name           VARCHAR(100)    NOT NULL        COMMENT '节点显示名称（中文，如"待内审"）',
    node_type           VARCHAR(20)     NOT NULL        COMMENT '节点类型：start（起始）/ end（终止）/ normal（普通串行）/ branch_group（分支组容器）/ branch（分支子节点）',
    node_category       VARCHAR(20)     DEFAULT 'active' COMMENT '节点分类：initial（初始）/ active（活跃）/ done（完成）/ terminal（终态）',
    parent_group_id     BIGINT                          COMMENT '所属分支组ID（node_type=branch时关联到branch_group的node_id）',
    sort_order          INT             DEFAULT 0       COMMENT '排序序号（同层级中的顺序）',
    position_x          INT             DEFAULT 0       COMMENT '画布X坐标（前端编辑器使用）',
    position_y          INT             DEFAULT 0       COMMENT '画布Y坐标（前端编辑器使用）',
    node_config         JSON                            COMMENT '节点扩展配置（JSON格式）',
    del_flag            INT             DEFAULT 0       COMMENT '逻辑删除：0=正常, 1=已删除',
    create_time         DATETIME        DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    update_time         DATETIME        DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (node_id),
    KEY idx_workflow (workflow_id, del_flag),
    KEY idx_parent_group (parent_group_id),
    UNIQUE KEY uk_workflow_node_key (workflow_id, node_key, del_flag)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='工作流节点表';


-- ---------------------------------------------------
-- 3. 工作流连线表（有向边）
-- 存储节点之间的连接关系，定义流转路径
-- ---------------------------------------------------
CREATE TABLE IF NOT EXISTS wf_workflow_edge (
    edge_id             BIGINT          AUTO_INCREMENT  COMMENT '连线ID（主键）',
    workflow_id         BIGINT          NOT NULL        COMMENT '所属工作流ID',
    source_node_id      BIGINT          NOT NULL        COMMENT '起始节点ID',
    target_node_id      BIGINT          NOT NULL        COMMENT '目标节点ID',
    edge_label          VARCHAR(100)                    COMMENT '连线标签（流转操作显示名，如"提交评审"）',
    edge_type           VARCHAR(20)     DEFAULT 'normal' COMMENT '连线类型：normal（普通）/ branch_in（进入分支组）/ branch_out（从分支组汇出）',
    sort_order          INT             DEFAULT 0       COMMENT '排序序号',
    del_flag            INT             DEFAULT 0       COMMENT '逻辑删除：0=正常, 1=已删除',
    create_time         DATETIME        DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    update_time         DATETIME        DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (edge_id),
    KEY idx_workflow (workflow_id, del_flag),
    KEY idx_source (source_node_id),
    KEY idx_target (target_node_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='工作流连线（有向边）表';


-- ---------------------------------------------------
-- 4. 节点触发条件表
-- 定义节点自动流转的触发条件（不设置则需人工手动流转）
-- ---------------------------------------------------
CREATE TABLE IF NOT EXISTS wf_node_trigger_condition (
    condition_id        BIGINT          AUTO_INCREMENT  COMMENT '条件ID（主键）',
    node_id             BIGINT          NOT NULL        COMMENT '所属节点ID（当前节点满足条件后自动流转到下一节点）',
    workflow_id         BIGINT          NOT NULL        COMMENT '所属工作流ID（冗余，便于查询）',
    condition_type      VARCHAR(50)     NOT NULL        COMMENT '条件类型：all_branches_done / specified_branches_done / all_children_status / field_check / manual',
    condition_config    JSON            NOT NULL        COMMENT '条件配置（JSON格式）',
    auto_transition     TINYINT         DEFAULT 1       COMMENT '条件满足后是否自动流转：1=自动, 0=仅高亮按钮',
    target_node_id      BIGINT                          COMMENT '条件满足后流转的目标节点ID',
    del_flag            INT             DEFAULT 0       COMMENT '逻辑删除',
    create_time         DATETIME        DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    update_time         DATETIME        DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (condition_id),
    KEY idx_node (node_id, del_flag),
    KEY idx_workflow (workflow_id, del_flag)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='工作流节点触发条件表';


-- ---------------------------------------------------
-- 5. 动态角色定义表
-- 由工作流分支节点产生的角色定义，取代硬编码的 developer_id、tester_id
-- ---------------------------------------------------
CREATE TABLE IF NOT EXISTS wf_workflow_dynamic_role (
    role_id             BIGINT          AUTO_INCREMENT  COMMENT '动态角色ID（主键）',
    workflow_id         BIGINT          NOT NULL        COMMENT '所属工作流ID',
    node_id             BIGINT                          COMMENT '关联的工作流节点ID（分支节点产生角色时关联）',
    role_key            VARCHAR(50)     NOT NULL        COMMENT '角色标识（英文，如 ui_design / art_resource）',
    role_name           VARCHAR(100)    NOT NULL        COMMENT '角色显示名称（中文，如"UI设计"）',
    role_type           VARCHAR(20)     DEFAULT 'branch' COMMENT '角色来源类型：branch（来自分支节点）/ node（来自串行节点）/ custom（自定义附加）',
    is_required         TINYINT         DEFAULT 0       COMMENT '是否必填：1=创建需求时必须分配, 0=可选',
    sort_order          INT             DEFAULT 0       COMMENT '显示排序',
    del_flag            INT             DEFAULT 0       COMMENT '逻辑删除',
    create_time         DATETIME        DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    update_time         DATETIME        DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (role_id),
    KEY idx_workflow (workflow_id, del_flag),
    KEY idx_node (node_id),
    UNIQUE KEY uk_workflow_role_key (workflow_id, role_key, del_flag)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='工作流动态角色定义表';


-- ---------------------------------------------------
-- 6. 实体角色人员分配表（实例数据）
-- 记录某个具体需求实例中，各动态角色分配的实际人员
-- ---------------------------------------------------
CREATE TABLE IF NOT EXISTS wf_entity_role_assignment (
    assignment_id       BIGINT          AUTO_INCREMENT  COMMENT '分配记录ID（主键）',
    entity_type         VARCHAR(50)     NOT NULL        COMMENT '实体类型：requirement',
    entity_id           BIGINT          NOT NULL        COMMENT '实体ID（如 req_id）',
    role_id             BIGINT          NOT NULL        COMMENT '动态角色ID（关联 wf_workflow_dynamic_role）',
    role_key            VARCHAR(50)     NOT NULL        COMMENT '角色标识（冗余，便于查询）',
    user_id             BIGINT                          COMMENT '分配的用户ID',
    user_name           VARCHAR(64)                     COMMENT '用户昵称（冗余，便于展示）',
    assigned_at         DATETIME        DEFAULT CURRENT_TIMESTAMP COMMENT '分配时间',
    assigned_by         VARCHAR(64)                     COMMENT '分配操作人',
    del_flag            INT             DEFAULT 0       COMMENT '逻辑删除',
    create_time         DATETIME        DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    update_time         DATETIME        DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (assignment_id),
    KEY idx_entity (entity_type, entity_id, del_flag),
    KEY idx_role (role_id),
    KEY idx_user (user_id),
    UNIQUE KEY uk_entity_role (entity_type, entity_id, role_id, del_flag)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='实体角色人员分配表';


-- ---------------------------------------------------
-- 7. 工作流流转日志表
-- 记录每一次状态流转操作，形成完整审计链路
-- ---------------------------------------------------
CREATE TABLE IF NOT EXISTS wf_workflow_transition_log (
    log_id              BIGINT          AUTO_INCREMENT  COMMENT '日志ID（主键）',
    workflow_id         BIGINT          NOT NULL        COMMENT '工作流ID',
    entity_type         VARCHAR(50)     NOT NULL        COMMENT '实体类型',
    entity_id           BIGINT          NOT NULL        COMMENT '实体ID',
    from_node_id        BIGINT                          COMMENT '源节点ID',
    from_node_name      VARCHAR(100)                    COMMENT '源节点名称（冗余快照）',
    from_status         VARCHAR(50)                     COMMENT '源状态标识',
    to_node_id          BIGINT          NOT NULL        COMMENT '目标节点ID',
    to_node_name        VARCHAR(100)                    COMMENT '目标节点名称（冗余快照）',
    to_status           VARCHAR(50)     NOT NULL        COMMENT '目标状态标识',
    trigger_type        VARCHAR(20)     NOT NULL        COMMENT '触发类型：manual（人工）/ auto（自动条件触发）/ system（系统联动）',
    operator_id         BIGINT                          COMMENT '操作人用户ID（人工触发时）',
    operator_name       VARCHAR(64)                     COMMENT '操作人昵称（冗余）',
    remark              VARCHAR(500)                    COMMENT '操作备注',
    extra_data          JSON                            COMMENT '扩展数据（JSON格式）',
    create_time         DATETIME        DEFAULT CURRENT_TIMESTAMP COMMENT '操作时间',
    PRIMARY KEY (log_id),
    KEY idx_entity (entity_type, entity_id),
    KEY idx_workflow (workflow_id),
    KEY idx_operator (operator_id),
    KEY idx_time (create_time)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='工作流流转日志表';


-- ---------------------------------------------------
-- 8. 系统预设工作流模板表
-- 存储系统内置的可一键套用的工作流模板
-- ---------------------------------------------------
CREATE TABLE IF NOT EXISTS wf_workflow_template (
    template_id         BIGINT          AUTO_INCREMENT  COMMENT '模板ID（主键）',
    template_name       VARCHAR(100)    NOT NULL        COMMENT '模板名称',
    template_desc       VARCHAR(500)                    COMMENT '模板描述',
    entity_type         VARCHAR(50)     NOT NULL        COMMENT '适用实体类型：requirement',
    template_data       JSON            NOT NULL        COMMENT '模板完整数据（含节点、连线、角色、条件的JSON快照）',
    is_system           TINYINT         DEFAULT 1       COMMENT '是否系统内置：1=内置不可删, 0=用户自定义模板',
    sort_order          INT             DEFAULT 0       COMMENT '显示排序',
    del_flag            INT             DEFAULT 0       COMMENT '逻辑删除',
    create_by           VARCHAR(64)                     COMMENT '创建人',
    create_time         DATETIME        DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    update_by           VARCHAR(64)                     COMMENT '更新人',
    update_time         DATETIME        DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (template_id),
    KEY idx_entity_type (entity_type, del_flag)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='工作流预设模板表';


-- ---------------------------------------------------
-- 9. 实体工作流状态关联表
-- 记录每个需求当前处于工作流的哪个节点、使用哪个工作流版本
-- ---------------------------------------------------
CREATE TABLE IF NOT EXISTS wf_entity_workflow_state (
    state_id            BIGINT          AUTO_INCREMENT  COMMENT '状态记录ID（主键）',
    entity_type         VARCHAR(50)     NOT NULL        COMMENT '实体类型：requirement',
    entity_id           BIGINT          NOT NULL        COMMENT '实体ID（如 req_id）',
    workflow_id         BIGINT          NOT NULL        COMMENT '绑定的工作流ID',
    workflow_version    INT             NOT NULL        COMMENT '绑定的工作流版本（创建时快照）',
    current_node_id     BIGINT          NOT NULL        COMMENT '当前所在节点ID',
    current_status      VARCHAR(50)     NOT NULL        COMMENT '当前状态标识（即 node_key）',
    current_node_name   VARCHAR(100)                    COMMENT '当前节点名称（冗余快照，便于展示）',
    entered_at          DATETIME        DEFAULT CURRENT_TIMESTAMP COMMENT '进入当前节点的时间',
    del_flag            INT             DEFAULT 0       COMMENT '逻辑删除',
    create_time         DATETIME        DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    update_time         DATETIME        DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (state_id),
    UNIQUE KEY uk_entity (entity_type, entity_id, del_flag),
    KEY idx_workflow (workflow_id),
    KEY idx_current_node (current_node_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='实体工作流状态关联表';


-- ---------------------------------------------------
-- 10. 分支节点执行状态表
-- 当需求流转到分支组时，记录每个分支的执行状态
-- ---------------------------------------------------
CREATE TABLE IF NOT EXISTS wf_branch_execution_state (
    exec_id             BIGINT          AUTO_INCREMENT  COMMENT '执行记录ID（主键）',
    entity_type         VARCHAR(50)     NOT NULL        COMMENT '实体类型：requirement',
    entity_id           BIGINT          NOT NULL        COMMENT '实体ID',
    branch_group_id     BIGINT          NOT NULL        COMMENT '分支组节点ID',
    branch_node_id      BIGINT          NOT NULL        COMMENT '分支子节点ID',
    branch_status       VARCHAR(20)     DEFAULT 'pending' COMMENT '分支执行状态：pending / in_progress / completed / skipped',
    started_at          DATETIME                        COMMENT '分支开始时间',
    completed_at        DATETIME                        COMMENT '分支完成时间',
    del_flag            INT             DEFAULT 0       COMMENT '逻辑删除',
    create_time         DATETIME        DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    update_time         DATETIME        DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (exec_id),
    KEY idx_entity (entity_type, entity_id, del_flag),
    KEY idx_branch_group (branch_group_id),
    UNIQUE KEY uk_entity_branch (entity_type, entity_id, branch_node_id, del_flag)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='分支节点执行状态表';


-- ---------------------------------------------------
-- 子任务表/子需求表新增字段（关联工作流分支节点）
-- ---------------------------------------------------
ALTER TABLE pm_task ADD COLUMN IF NOT EXISTS workflow_branch_id BIGINT COMMENT '关联的工作流分支节点ID' AFTER sub_requirement_id;
ALTER TABLE pm_sub_requirement ADD COLUMN IF NOT EXISTS workflow_branch_id BIGINT COMMENT '关联的工作流分支节点ID' AFTER parent_sub_id;


-- ---------------------------------------------------
-- 插入系统预设工作流模板数据
-- ---------------------------------------------------

-- 模板一：标准软件研发流程
INSERT INTO wf_workflow_template (template_name, template_desc, entity_type, template_data, is_system, sort_order, create_by)
VALUES (
    '标准软件研发流程',
    '适用于常规软件项目的标准研发工作流：草稿→待评审→开发中→测试中→待验收→已完成',
    'requirement',
    JSON_OBJECT(
        'nodes', JSON_ARRAY(
            JSON_OBJECT('node_key', 'draft', 'node_name', '草稿', 'node_type', 'start', 'node_category', 'initial', 'sort_order', 0, 'position_x', 100, 'position_y', 300, 'node_config', JSON_OBJECT()),
            JSON_OBJECT('node_key', 'reviewing', 'node_name', '待评审', 'node_type', 'normal', 'node_category', 'active', 'sort_order', 1, 'position_x', 300, 'position_y', 300, 'node_config', JSON_OBJECT('notify_on_enter', true)),
            JSON_OBJECT('node_key', 'developing', 'node_name', '开发中', 'node_type', 'normal', 'node_category', 'active', 'sort_order', 2, 'position_x', 500, 'position_y', 300, 'node_config', JSON_OBJECT()),
            JSON_OBJECT('node_key', 'testing', 'node_name', '测试中', 'node_type', 'normal', 'node_category', 'active', 'sort_order', 3, 'position_x', 700, 'position_y', 300, 'node_config', JSON_OBJECT()),
            JSON_OBJECT('node_key', 'accepting', 'node_name', '待验收', 'node_type', 'normal', 'node_category', 'active', 'sort_order', 4, 'position_x', 900, 'position_y', 300, 'node_config', JSON_OBJECT()),
            JSON_OBJECT('node_key', 'completed', 'node_name', '已完成', 'node_type', 'end', 'node_category', 'terminal', 'sort_order', 5, 'position_x', 1100, 'position_y', 300, 'node_config', JSON_OBJECT())
        ),
        'edges', JSON_ARRAY(
            JSON_OBJECT('source', 'draft', 'target', 'reviewing', 'label', '提交评审', 'edge_type', 'normal'),
            JSON_OBJECT('source', 'reviewing', 'target', 'developing', 'label', '评审通过', 'edge_type', 'normal'),
            JSON_OBJECT('source', 'developing', 'target', 'testing', 'label', '提测', 'edge_type', 'normal'),
            JSON_OBJECT('source', 'testing', 'target', 'accepting', 'label', '测试通过', 'edge_type', 'normal'),
            JSON_OBJECT('source', 'accepting', 'target', 'completed', 'label', '验收通过', 'edge_type', 'normal')
        ),
        'dynamic_roles', JSON_ARRAY(
            JSON_OBJECT('role_key', 'developer', 'role_name', '开发人员', 'role_type', 'custom', 'is_required', 1, 'sort_order', 1),
            JSON_OBJECT('role_key', 'tester', 'role_name', '测试人员', 'role_type', 'custom', 'is_required', 1, 'sort_order', 2)
        ),
        'trigger_conditions', JSON_ARRAY()
    ),
    1,
    1,
    'system'
);

-- 模板二：敏捷迭代流程
INSERT INTO wf_workflow_template (template_name, template_desc, entity_type, template_data, is_system, sort_order, create_by)
VALUES (
    '敏捷迭代流程',
    '适用于敏捷开发团队：草稿→已排期→开发中→代码评审→测试中→待发布→已完成',
    'requirement',
    JSON_OBJECT(
        'nodes', JSON_ARRAY(
            JSON_OBJECT('node_key', 'draft', 'node_name', '草稿', 'node_type', 'start', 'node_category', 'initial', 'sort_order', 0, 'position_x', 80, 'position_y', 300, 'node_config', JSON_OBJECT()),
            JSON_OBJECT('node_key', 'scheduled', 'node_name', '已排期', 'node_type', 'normal', 'node_category', 'active', 'sort_order', 1, 'position_x', 250, 'position_y', 300, 'node_config', JSON_OBJECT()),
            JSON_OBJECT('node_key', 'developing', 'node_name', '开发中', 'node_type', 'normal', 'node_category', 'active', 'sort_order', 2, 'position_x', 420, 'position_y', 300, 'node_config', JSON_OBJECT()),
            JSON_OBJECT('node_key', 'code_review', 'node_name', '代码评审', 'node_type', 'normal', 'node_category', 'active', 'sort_order', 3, 'position_x', 590, 'position_y', 300, 'node_config', JSON_OBJECT('notify_on_enter', true)),
            JSON_OBJECT('node_key', 'testing', 'node_name', '测试中', 'node_type', 'normal', 'node_category', 'active', 'sort_order', 4, 'position_x', 760, 'position_y', 300, 'node_config', JSON_OBJECT()),
            JSON_OBJECT('node_key', 'pre_release', 'node_name', '待发布', 'node_type', 'normal', 'node_category', 'active', 'sort_order', 5, 'position_x', 930, 'position_y', 300, 'node_config', JSON_OBJECT()),
            JSON_OBJECT('node_key', 'completed', 'node_name', '已完成', 'node_type', 'end', 'node_category', 'terminal', 'sort_order', 6, 'position_x', 1100, 'position_y', 300, 'node_config', JSON_OBJECT())
        ),
        'edges', JSON_ARRAY(
            JSON_OBJECT('source', 'draft', 'target', 'scheduled', 'label', '排入迭代', 'edge_type', 'normal'),
            JSON_OBJECT('source', 'scheduled', 'target', 'developing', 'label', '开始开发', 'edge_type', 'normal'),
            JSON_OBJECT('source', 'developing', 'target', 'code_review', 'label', '提交评审', 'edge_type', 'normal'),
            JSON_OBJECT('source', 'code_review', 'target', 'testing', 'label', '评审通过', 'edge_type', 'normal'),
            JSON_OBJECT('source', 'testing', 'target', 'pre_release', 'label', '测试通过', 'edge_type', 'normal'),
            JSON_OBJECT('source', 'pre_release', 'target', 'completed', 'label', '发布完成', 'edge_type', 'normal')
        ),
        'dynamic_roles', JSON_ARRAY(
            JSON_OBJECT('role_key', 'developer', 'role_name', '开发人员', 'role_type', 'custom', 'is_required', 1, 'sort_order', 1),
            JSON_OBJECT('role_key', 'code_reviewer', 'role_name', '代码评审人', 'role_type', 'custom', 'is_required', 0, 'sort_order', 2),
            JSON_OBJECT('role_key', 'tester', 'role_name', '测试人员', 'role_type', 'custom', 'is_required', 1, 'sort_order', 3)
        ),
        'trigger_conditions', JSON_ARRAY()
    ),
    1,
    2,
    'system'
);

-- 模板三：游戏研发流程（含并行分支）
INSERT INTO wf_workflow_template (template_name, template_desc, entity_type, template_data, is_system, sort_order, create_by)
VALUES (
    '游戏研发流程',
    '适用于游戏项目的多角色并行研发流程，包含UI设计、美术、策划、测试、前端、后端6个并行分支',
    'requirement',
    JSON_OBJECT(
        'nodes', JSON_ARRAY(
            JSON_OBJECT('node_key', 'draft', 'node_name', '草稿', 'node_type', 'start', 'node_category', 'initial', 'sort_order', 0, 'position_x', 80, 'position_y', 400, 'node_config', JSON_OBJECT()),
            JSON_OBJECT('node_key', 'internal_review', 'node_name', '待内审', 'node_type', 'normal', 'node_category', 'active', 'sort_order', 1, 'position_x', 250, 'position_y', 400, 'node_config', JSON_OBJECT('notify_on_enter', true)),
            JSON_OBJECT('node_key', 'tech_review', 'node_name', '待开发技术评审', 'node_type', 'normal', 'node_category', 'active', 'sort_order', 2, 'position_x', 450, 'position_y', 400, 'node_config', JSON_OBJECT('notify_on_enter', true)),
            JSON_OBJECT('node_key', 'dev_group', 'node_name', '待开发', 'node_type', 'branch_group', 'node_category', 'active', 'sort_order', 3, 'position_x', 700, 'position_y', 400, 'node_config', JSON_OBJECT()),
            JSON_OBJECT('node_key', 'ui_design', 'node_name', 'UI设计', 'node_type', 'branch', 'node_category', 'active', 'sort_order', 0, 'position_x', 650, 'position_y', 150, 'node_config', JSON_OBJECT(), 'parent_group_key', 'dev_group'),
            JSON_OBJECT('node_key', 'art_resource', 'node_name', '美术资源', 'node_type', 'branch', 'node_category', 'active', 'sort_order', 1, 'position_x', 800, 'position_y', 150, 'node_config', JSON_OBJECT(), 'parent_group_key', 'dev_group'),
            JSON_OBJECT('node_key', 'num_planning', 'node_name', '数值策划', 'node_type', 'branch', 'node_category', 'active', 'sort_order', 2, 'position_x', 650, 'position_y', 350, 'node_config', JSON_OBJECT(), 'parent_group_key', 'dev_group'),
            JSON_OBJECT('node_key', 'game_test', 'node_name', '游戏测试', 'node_type', 'branch', 'node_category', 'active', 'sort_order', 3, 'position_x', 800, 'position_y', 350, 'node_config', JSON_OBJECT(), 'parent_group_key', 'dev_group'),
            JSON_OBJECT('node_key', 'app_dev', 'node_name', 'APP开发', 'node_type', 'branch', 'node_category', 'active', 'sort_order', 4, 'position_x', 650, 'position_y', 550, 'node_config', JSON_OBJECT(), 'parent_group_key', 'dev_group'),
            JSON_OBJECT('node_key', 'backend_dev', 'node_name', '后端开发', 'node_type', 'branch', 'node_category', 'active', 'sort_order', 5, 'position_x', 800, 'position_y', 550, 'node_config', JSON_OBJECT(), 'parent_group_key', 'dev_group'),
            JSON_OBJECT('node_key', 'wait_test', 'node_name', '待测试', 'node_type', 'normal', 'node_category', 'active', 'sort_order', 4, 'position_x', 950, 'position_y', 400, 'node_config', JSON_OBJECT()),
            JSON_OBJECT('node_key', 'testing', 'node_name', '测试中', 'node_type', 'normal', 'node_category', 'active', 'sort_order', 5, 'position_x', 1100, 'position_y', 400, 'node_config', JSON_OBJECT()),
            JSON_OBJECT('node_key', 'wait_acceptance', 'node_name', '待验收', 'node_type', 'normal', 'node_category', 'active', 'sort_order', 6, 'position_x', 1250, 'position_y', 400, 'node_config', JSON_OBJECT()),
            JSON_OBJECT('node_key', 'accepting', 'node_name', '验收中', 'node_type', 'normal', 'node_category', 'active', 'sort_order', 7, 'position_x', 1400, 'position_y', 400, 'node_config', JSON_OBJECT()),
            JSON_OBJECT('node_key', 'pre_release', 'node_name', '准备上线', 'node_type', 'normal', 'node_category', 'active', 'sort_order', 8, 'position_x', 1550, 'position_y', 400, 'node_config', JSON_OBJECT()),
            JSON_OBJECT('node_key', 'completed', 'node_name', '已完成', 'node_type', 'end', 'node_category', 'terminal', 'sort_order', 9, 'position_x', 1700, 'position_y', 400, 'node_config', JSON_OBJECT())
        ),
        'edges', JSON_ARRAY(
            JSON_OBJECT('source', 'draft', 'target', 'internal_review', 'label', '提交内审', 'edge_type', 'normal'),
            JSON_OBJECT('source', 'internal_review', 'target', 'tech_review', 'label', '内审通过', 'edge_type', 'normal'),
            JSON_OBJECT('source', 'tech_review', 'target', 'dev_group', 'label', '技术评审通过', 'edge_type', 'normal'),
            JSON_OBJECT('source', 'dev_group', 'target', 'ui_design', 'label', '', 'edge_type', 'branch_in'),
            JSON_OBJECT('source', 'dev_group', 'target', 'art_resource', 'label', '', 'edge_type', 'branch_in'),
            JSON_OBJECT('source', 'dev_group', 'target', 'num_planning', 'label', '', 'edge_type', 'branch_in'),
            JSON_OBJECT('source', 'dev_group', 'target', 'game_test', 'label', '', 'edge_type', 'branch_in'),
            JSON_OBJECT('source', 'dev_group', 'target', 'app_dev', 'label', '', 'edge_type', 'branch_in'),
            JSON_OBJECT('source', 'dev_group', 'target', 'backend_dev', 'label', '', 'edge_type', 'branch_in'),
            JSON_OBJECT('source', 'ui_design', 'target', 'wait_test', 'label', '', 'edge_type', 'branch_out'),
            JSON_OBJECT('source', 'art_resource', 'target', 'wait_test', 'label', '', 'edge_type', 'branch_out'),
            JSON_OBJECT('source', 'num_planning', 'target', 'wait_test', 'label', '', 'edge_type', 'branch_out'),
            JSON_OBJECT('source', 'game_test', 'target', 'wait_test', 'label', '', 'edge_type', 'branch_out'),
            JSON_OBJECT('source', 'app_dev', 'target', 'wait_test', 'label', '', 'edge_type', 'branch_out'),
            JSON_OBJECT('source', 'backend_dev', 'target', 'wait_test', 'label', '', 'edge_type', 'branch_out'),
            JSON_OBJECT('source', 'wait_test', 'target', 'testing', 'label', '开始测试', 'edge_type', 'normal'),
            JSON_OBJECT('source', 'testing', 'target', 'wait_acceptance', 'label', '测试完成', 'edge_type', 'normal'),
            JSON_OBJECT('source', 'wait_acceptance', 'target', 'accepting', 'label', '开始验收', 'edge_type', 'normal'),
            JSON_OBJECT('source', 'accepting', 'target', 'pre_release', 'label', '验收通过', 'edge_type', 'normal'),
            JSON_OBJECT('source', 'pre_release', 'target', 'completed', 'label', '上线完成', 'edge_type', 'normal')
        ),
        'dynamic_roles', JSON_ARRAY(
            JSON_OBJECT('role_key', 'ui_design', 'role_name', 'UI设计', 'role_type', 'branch', 'is_required', 0, 'sort_order', 1),
            JSON_OBJECT('role_key', 'art_resource', 'role_name', '美术资源', 'role_type', 'branch', 'is_required', 0, 'sort_order', 2),
            JSON_OBJECT('role_key', 'num_planning', 'role_name', '数值策划', 'role_type', 'branch', 'is_required', 0, 'sort_order', 3),
            JSON_OBJECT('role_key', 'game_test', 'role_name', '游戏测试', 'role_type', 'branch', 'is_required', 0, 'sort_order', 4),
            JSON_OBJECT('role_key', 'app_dev', 'role_name', 'APP开发', 'role_type', 'branch', 'is_required', 0, 'sort_order', 5),
            JSON_OBJECT('role_key', 'backend_dev', 'role_name', '后端开发', 'role_type', 'branch', 'is_required', 0, 'sort_order', 6)
        ),
        'trigger_conditions', JSON_ARRAY(
            JSON_OBJECT(
                'node_key', 'wait_test',
                'condition_type', 'all_branches_done',
                'auto_transition', 0,
                'config', JSON_OBJECT(
                    'branch_group_key', 'dev_group',
                    'exclude_branches', JSON_ARRAY('game_test'),
                    'required_status', JSON_ARRAY('completed', 'online')
                )
            ),
            JSON_OBJECT(
                'node_key', 'wait_acceptance',
                'condition_type', 'all_children_status',
                'auto_transition', 1,
                'config', JSON_OBJECT(
                    'child_types', JSON_ARRAY('sub_requirement', 'task'),
                    'required_status', JSON_ARRAY('completed', 'online'),
                    'match_mode', 'all'
                )
            )
        )
    ),
    1,
    3,
    'system'
);


-- ---------------------------------------------------
-- 插入工作流管理相关菜单数据
-- ---------------------------------------------------
INSERT INTO sys_menu (menu_name, parent_id, order_num, path, component, menu_type, visible, status, perms, icon, create_by, create_time)
VALUES
('工作流管理', 0, 15, 'workflow', NULL, 'M', '0', '0', '', 'workflow', 'system', NOW());

SET @workflow_parent_id = LAST_INSERT_ID();

INSERT INTO sys_menu (menu_name, parent_id, order_num, path, component, menu_type, visible, status, perms, icon, create_by, create_time)
VALUES
('工作流配置', @workflow_parent_id, 1, 'config', 'WorkflowMgt/WorkflowListView', 'C', '0', '0', 'workflow:config:list', 'setting', 'system', NOW()),
('工作流编辑器', @workflow_parent_id, 2, 'editor/:id?', 'WorkflowMgt/WorkflowEditorView', 'C', '1', '0', 'workflow:config:edit', 'edit', 'system', NOW()),
('工作流模板', @workflow_parent_id, 3, 'templates', 'WorkflowMgt/WorkflowTemplateView', 'C', '0', '0', 'workflow:template:list', 'document', 'system', NOW());

-- 新增工作流相关按钮权限
INSERT INTO sys_menu (menu_name, parent_id, order_num, path, component, menu_type, visible, status, perms, icon, create_by, create_time)
SELECT '创建工作流', menu_id, 1, '', NULL, 'F', '0', '0', 'workflow:config:create', '#', 'system', NOW()
FROM sys_menu WHERE menu_name = '工作流配置' AND parent_id = @workflow_parent_id;

INSERT INTO sys_menu (menu_name, parent_id, order_num, path, component, menu_type, visible, status, perms, icon, create_by, create_time)
SELECT '编辑工作流', menu_id, 2, '', NULL, 'F', '0', '0', 'workflow:config:edit', '#', 'system', NOW()
FROM sys_menu WHERE menu_name = '工作流配置' AND parent_id = @workflow_parent_id;

INSERT INTO sys_menu (menu_name, parent_id, order_num, path, component, menu_type, visible, status, perms, icon, create_by, create_time)
SELECT '删除工作流', menu_id, 3, '', NULL, 'F', '0', '0', 'workflow:config:delete', '#', 'system', NOW()
FROM sys_menu WHERE menu_name = '工作流配置' AND parent_id = @workflow_parent_id;
