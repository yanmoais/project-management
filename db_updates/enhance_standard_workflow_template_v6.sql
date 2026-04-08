-- ============================================================
-- 标准软件研发流程模板 v6：新增"开发中"状态节点
-- 执行时间：2026-03-30
-- 变更说明：
--   1. 在"待技术评审"与角色配置分支组之间新增 normal 类型节点"开发中"(developing)
--   2. 连线调整：tech_review → developing (normal)、developing → dev_branch_group (trigger)
--   3. 回退边调整：test_branch_group 退回目标从 dev_branch_group 改为 developing
--   4. "开发中"作为需求可见的业务状态参与状态流转和下拉选项展示
--   5. 角色配置分支组(dev_branch_group)仅作内部角色配置/子任务管理，不参与状态展示
-- 执行前提：已存在 template_name='标准软件研发流程' 的模板记录
-- ============================================================

UPDATE wf_workflow_template
SET
    template_desc = '标准软件研发工作流（含并行开发分支+测试分支+角色动态字段）：草稿→待评审→待技术评审→开发中→并行开发(前端/后端)→待测试→测试中(测试人员分支)→待验收→准备上线→已完成',
    template_data = JSON_OBJECT(
        'nodes', JSON_ARRAY(
            -- 起始节点
            JSON_OBJECT(
                'node_key',      'draft',
                'node_name',     '草稿',
                'node_type',     'start',
                'node_category', 'initial',
                'sort_order',    0,
                'position_x',    100,
                'position_y',    300,
                'node_config',   JSON_OBJECT(),
                'roles',         JSON_ARRAY()
            ),
            -- 评审阶段
            JSON_OBJECT(
                'node_key',      'reviewing',
                'node_name',     '待评审',
                'node_type',     'normal',
                'node_category', 'active',
                'sort_order',    1,
                'position_x',    300,
                'position_y',    300,
                'node_config',   JSON_OBJECT('notify_on_enter', TRUE),
                'roles',         JSON_ARRAY(
                    JSON_OBJECT('role_key', 'product_manager', 'role_name', '产品经理', 'is_required', 0)
                )
            ),
            JSON_OBJECT(
                'node_key',      'tech_review',
                'node_name',     '待技术评审',
                'node_type',     'normal',
                'node_category', 'active',
                'sort_order',    2,
                'position_x',    500,
                'position_y',    300,
                'node_config',   JSON_OBJECT('notify_on_enter', TRUE),
                'roles',         JSON_ARRAY(
                    JSON_OBJECT('role_key', 'tech_reviewer', 'role_name', '技术评审人', 'is_required', 0)
                )
            ),
            -- 新增：开发中（normal 类型，参与需求状态流转）
            JSON_OBJECT(
                'node_key',      'developing',
                'node_name',     '开发中',
                'node_type',     'normal',
                'node_category', 'active',
                'sort_order',    3,
                'position_x',    700,
                'position_y',    300,
                'node_config',   JSON_OBJECT('notify_on_enter', TRUE),
                'roles',         JSON_ARRAY()
            ),
            -- 并行分支组：角色配置（不参与需求状态展示）
            JSON_OBJECT(
                'node_key',      'dev_branch_group',
                'node_name',     '开发角色配置',
                'node_type',     'branch_group',
                'node_category', 'active',
                'sort_order',    4,
                'position_x',    900,
                'position_y',    300,
                'node_config',   JSON_OBJECT('branch_mode', 'parallel', 'convergence_rule', 'all_done'),
                'roles',         JSON_ARRAY()
            ),
            -- 开发分支1：前端开发
            JSON_OBJECT(
                'node_key',      'branch_frontend',
                'node_name',     '前端开发',
                'node_type',     'branch',
                'node_category', 'active',
                'sort_order',    5,
                'position_x',    900,
                'position_y',    150,
                'node_config',   JSON_OBJECT(),
                'parent_group_key', 'dev_branch_group',
                'roles',         JSON_ARRAY(
                    JSON_OBJECT('role_key', 'frontend_dev', 'role_name', '前端开发', 'is_required', 1)
                )
            ),
            -- 开发分支2：后端开发
            JSON_OBJECT(
                'node_key',      'branch_backend',
                'node_name',     '后端开发',
                'node_type',     'branch',
                'node_category', 'active',
                'sort_order',    6,
                'position_x',    900,
                'position_y',    450,
                'node_config',   JSON_OBJECT(),
                'parent_group_key', 'dev_branch_group',
                'roles',         JSON_ARRAY(
                    JSON_OBJECT('role_key', 'backend_dev', 'role_name', '后端开发', 'is_required', 1)
                )
            ),
            -- 待测试（开发分支汇聚后进入）
            JSON_OBJECT(
                'node_key',      'pending_test',
                'node_name',     '待测试',
                'node_type',     'normal',
                'node_category', 'active',
                'sort_order',    7,
                'position_x',    1100,
                'position_y',    300,
                'node_config',   JSON_OBJECT('notify_on_enter', TRUE),
                'roles',         JSON_ARRAY()
            ),
            -- 测试分支组：角色配置（不参与需求状态展示）
            JSON_OBJECT(
                'node_key',      'test_branch_group',
                'node_name',     '测试角色配置',
                'node_type',     'branch_group',
                'node_category', 'active',
                'sort_order',    8,
                'position_x',    1300,
                'position_y',    300,
                'node_config',   JSON_OBJECT('branch_mode', 'parallel', 'convergence_rule', 'all_done'),
                'roles',         JSON_ARRAY()
            ),
            -- 测试分支：测试人员
            JSON_OBJECT(
                'node_key',      'branch_tester',
                'node_name',     '测试人员',
                'node_type',     'branch',
                'node_category', 'active',
                'sort_order',    9,
                'position_x',    1300,
                'position_y',    150,
                'node_config',   JSON_OBJECT(),
                'parent_group_key', 'test_branch_group',
                'roles',         JSON_ARRAY(
                    JSON_OBJECT('role_key', 'tester', 'role_name', '测试人员', 'is_required', 1)
                )
            ),
            -- 验收阶段
            JSON_OBJECT(
                'node_key',      'accepting',
                'node_name',     '待验收',
                'node_type',     'normal',
                'node_category', 'active',
                'sort_order',    10,
                'position_x',    1500,
                'position_y',    300,
                'node_config',   JSON_OBJECT('notify_on_enter', TRUE),
                'roles',         JSON_ARRAY(
                    JSON_OBJECT('role_key', 'product_manager', 'role_name', '产品经理', 'is_required', 0)
                )
            ),
            JSON_OBJECT(
                'node_key',      'ready_for_release',
                'node_name',     '准备上线',
                'node_type',     'normal',
                'node_category', 'active',
                'sort_order',    11,
                'position_x',    1700,
                'position_y',    300,
                'node_config',   JSON_OBJECT('notify_on_enter', TRUE),
                'roles',         JSON_ARRAY()
            ),
            -- 结束节点
            JSON_OBJECT(
                'node_key',      'completed',
                'node_name',     '已完成',
                'node_type',     'end',
                'node_category', 'terminal',
                'sort_order',    12,
                'position_x',    1900,
                'position_y',    300,
                'node_config',   JSON_OBJECT(),
                'roles',         JSON_ARRAY()
            )
        ),
        'edges', JSON_ARRAY(
            -- 主流程连线
            JSON_OBJECT('source_node_key', 'draft',             'target_node_key', 'reviewing',          'edge_name', '提交评审',       'edge_type', 'normal'),
            JSON_OBJECT('source_node_key', 'reviewing',         'target_node_key', 'tech_review',        'edge_name', '评审通过',       'edge_type', 'normal'),
            JSON_OBJECT('source_node_key', 'reviewing',         'target_node_key', 'draft',              'edge_name', '退回草稿',       'edge_type', 'reject'),
            -- 待技术评审 → 开发中（用户操作）
            JSON_OBJECT('source_node_key', 'tech_review',       'target_node_key', 'developing',         'edge_name', '技术评审通过',   'edge_type', 'normal'),
            JSON_OBJECT('source_node_key', 'tech_review',       'target_node_key', 'reviewing',          'edge_name', '重新评审',       'edge_type', 'reject'),
            -- 开发中 → 角色配置分支组（自动触发，用户不可见）
            JSON_OBJECT('source_node_key', 'developing',        'target_node_key', 'dev_branch_group',   'edge_name', '进入角色配置',   'edge_type', 'trigger'),
            -- 开发分支组内部连线（branch_in）
            JSON_OBJECT('source_node_key', 'dev_branch_group',  'target_node_key', 'branch_frontend',    'edge_name', '前端开发分支',   'edge_type', 'branch_in'),
            JSON_OBJECT('source_node_key', 'dev_branch_group',  'target_node_key', 'branch_backend',     'edge_name', '后端开发分支',   'edge_type', 'branch_in'),
            -- 开发分支汇出到待测试
            JSON_OBJECT('source_node_key', 'branch_frontend',   'target_node_key', 'pending_test',       'edge_name', '前端完成',       'edge_type', 'branch_out'),
            JSON_OBJECT('source_node_key', 'branch_backend',    'target_node_key', 'pending_test',       'edge_name', '后端完成',       'edge_type', 'branch_out'),
            -- 待测试→测试分支组（自动触发）
            JSON_OBJECT('source_node_key', 'pending_test',      'target_node_key', 'test_branch_group',  'edge_name', '进入测试配置',   'edge_type', 'trigger'),
            -- 测试分支组内部连线（branch_in）
            JSON_OBJECT('source_node_key', 'test_branch_group', 'target_node_key', 'branch_tester',      'edge_name', '测试人员分支',   'edge_type', 'branch_in'),
            -- 测试分支汇出到待验收
            JSON_OBJECT('source_node_key', 'branch_tester',     'target_node_key', 'accepting',          'edge_name', '测试完成',       'edge_type', 'branch_out'),
            -- 回退边：退回到"开发中"（而非分支组）
            JSON_OBJECT('source_node_key', 'test_branch_group', 'target_node_key', 'developing',         'edge_name', '退回开发',       'edge_type', 'reject'),
            -- 验收阶段连线
            JSON_OBJECT('source_node_key', 'accepting',         'target_node_key', 'ready_for_release',  'edge_name', '验收通过',       'edge_type', 'normal'),
            JSON_OBJECT('source_node_key', 'accepting',         'target_node_key', 'test_branch_group',  'edge_name', '验收不通过',     'edge_type', 'reject'),
            JSON_OBJECT('source_node_key', 'ready_for_release', 'target_node_key', 'completed',          'edge_name', '确认上线',       'edge_type', 'normal')
        ),
        'trigger_conditions', JSON_ARRAY(
            -- 开发分支全部完成后自动汇聚到待测试
            JSON_OBJECT(
                'node_key',         'dev_branch_group',
                'condition_type',   'all_branches_done',
                'condition_config', JSON_OBJECT(
                    'required_status',  'completed',
                    'exclude_branches', JSON_ARRAY()
                ),
                'auto_transition',  1,
                'target_node_key',  'pending_test'
            ),
            -- 测试分支全部完成后自动汇聚到待验收
            JSON_OBJECT(
                'node_key',         'test_branch_group',
                'condition_type',   'all_branches_done',
                'condition_config', JSON_OBJECT(
                    'required_status',  'completed',
                    'exclude_branches', JSON_ARRAY()
                ),
                'auto_transition',  1,
                'target_node_key',  'accepting'
            )
        ),
        'dynamic_roles', JSON_ARRAY(
            JSON_OBJECT('role_key', 'product_manager', 'role_name', '产品经理',     'role_type', 'custom', 'is_required', 0, 'sort_order', 1),
            JSON_OBJECT('role_key', 'tech_reviewer',   'role_name', '技术评审人',   'role_type', 'custom', 'is_required', 0, 'sort_order', 2),
            JSON_OBJECT('role_key', 'frontend_dev',    'role_name', '前端开发',     'role_type', 'branch', 'is_required', 1, 'sort_order', 3),
            JSON_OBJECT('role_key', 'backend_dev',     'role_name', '后端开发',     'role_type', 'branch', 'is_required', 1, 'sort_order', 4),
            JSON_OBJECT('role_key', 'tester',          'role_name', '测试人员',     'role_type', 'branch', 'is_required', 1, 'sort_order', 5)
        )
    ),
    update_by = 'system',
    update_time = NOW()
WHERE template_name = '标准软件研发流程'
  AND entity_type = 'requirement'
  AND is_system = 1
  AND del_flag = 0;
