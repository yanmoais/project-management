-- ============================================================
-- 标准软件研发流程模板 v3：增加并行分支组（开发角色动态配置）
-- 执行时间：2026-03-29
-- 变更说明：
--   1. "开发中"节点替换为"并行分支组"，包含前端开发、后端开发两个默认分支
--   2. 分支角色数量和名称由用户在编辑器中动态配置，此模板仅提供基础预设
--   3. 全部分支完成后自动汇聚到"待测试"节点（trigger 条件）
--   4. 测试中→待验收：手动流转，不强制要求测试用例全通过
--   5. 增加测试角色分支节点用于测试阶段（独立串联，非并行分支内部）
-- 执行前提：已存在 template_name='标准软件研发流程' 的模板记录
-- ============================================================

UPDATE wf_workflow_template
SET
    template_desc = '标准软件研发工作流（含并行开发分支+测试后行机制）：草稿→待评审→待技术评审→并行开发(角色动态)→待测试→测试中→待验收→验收中→准备上线→已完成',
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
            -- 并行分支组：开发阶段（用户可在编辑器中动态添加/删除分支角色）
            JSON_OBJECT(
                'node_key',      'dev_branch_group',
                'node_name',     '开发中',
                'node_type',     'branch_group',
                'node_category', 'active',
                'sort_order',    3,
                'position_x',    750,
                'position_y',    300,
                'node_config',   JSON_OBJECT('branch_mode', 'parallel', 'convergence_rule', 'all_done'),
                'roles',         JSON_ARRAY()
            ),
            -- 分支1：前端开发
            JSON_OBJECT(
                'node_key',      'branch_frontend',
                'node_name',     '前端开发',
                'node_type',     'branch',
                'node_category', 'active',
                'sort_order',    4,
                'position_x',    750,
                'position_y',    150,
                'node_config',   JSON_OBJECT(),
                'parent_group_key', 'dev_branch_group',
                'roles',         JSON_ARRAY(
                    JSON_OBJECT('role_key', 'frontend_dev', 'role_name', '前端开发', 'is_required', 1)
                )
            ),
            -- 分支2：后端开发
            JSON_OBJECT(
                'node_key',      'branch_backend',
                'node_name',     '后端开发',
                'node_type',     'branch',
                'node_category', 'active',
                'sort_order',    5,
                'position_x',    750,
                'position_y',    450,
                'node_config',   JSON_OBJECT(),
                'parent_group_key', 'dev_branch_group',
                'roles',         JSON_ARRAY(
                    JSON_OBJECT('role_key', 'backend_dev', 'role_name', '后端开发', 'is_required', 1)
                )
            ),
            -- 测试阶段（串联，不在并行分支组内）
            JSON_OBJECT(
                'node_key',      'pending_test',
                'node_name',     '待测试',
                'node_type',     'normal',
                'node_category', 'active',
                'sort_order',    6,
                'position_x',    1000,
                'position_y',    300,
                'node_config',   JSON_OBJECT('notify_on_enter', TRUE),
                'roles',         JSON_ARRAY(
                    JSON_OBJECT('role_key', 'tester', 'role_name', '测试人员', 'is_required', 1)
                )
            ),
            JSON_OBJECT(
                'node_key',      'testing',
                'node_name',     '测试中',
                'node_type',     'normal',
                'node_category', 'active',
                'sort_order',    7,
                'position_x',    1200,
                'position_y',    300,
                'node_config',   JSON_OBJECT(),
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
                'sort_order',    8,
                'position_x',    1400,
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
                'sort_order',    9,
                'position_x',    1600,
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
                'sort_order',    10,
                'position_x',    1800,
                'position_y',    300,
                'node_config',   JSON_OBJECT(),
                'roles',         JSON_ARRAY()
            )
        ),
        'edges', JSON_ARRAY(
            -- 主流程连线
            JSON_OBJECT('source_node_key', 'draft',             'target_node_key', 'reviewing',         'edge_name', '提交评审',       'edge_type', 'normal'),
            JSON_OBJECT('source_node_key', 'reviewing',         'target_node_key', 'tech_review',       'edge_name', '评审通过',       'edge_type', 'normal'),
            JSON_OBJECT('source_node_key', 'reviewing',         'target_node_key', 'draft',             'edge_name', '退回草稿',       'edge_type', 'reject'),
            JSON_OBJECT('source_node_key', 'tech_review',       'target_node_key', 'dev_branch_group',  'edge_name', '技术评审通过',   'edge_type', 'normal'),
            JSON_OBJECT('source_node_key', 'tech_review',       'target_node_key', 'reviewing',         'edge_name', '重新评审',       'edge_type', 'reject'),
            -- 分支组内部连线（branch_in：分支组→各分支）
            JSON_OBJECT('source_node_key', 'dev_branch_group',  'target_node_key', 'branch_frontend',   'edge_name', '前端开发分支',   'edge_type', 'branch_in'),
            JSON_OBJECT('source_node_key', 'dev_branch_group',  'target_node_key', 'branch_backend',    'edge_name', '后端开发分支',   'edge_type', 'branch_in'),
            -- 分支汇出连线（branch_out：各分支→待测试）
            JSON_OBJECT('source_node_key', 'branch_frontend',   'target_node_key', 'pending_test',      'edge_name', '前端完成',       'edge_type', 'branch_out'),
            JSON_OBJECT('source_node_key', 'branch_backend',    'target_node_key', 'pending_test',      'edge_name', '后端完成',       'edge_type', 'branch_out'),
            -- 测试阶段连线
            JSON_OBJECT('source_node_key', 'pending_test',      'target_node_key', 'testing',           'edge_name', '开始测试',       'edge_type', 'normal'),
            JSON_OBJECT('source_node_key', 'testing',           'target_node_key', 'accepting',         'edge_name', '测试完成',       'edge_type', 'normal'),
            JSON_OBJECT('source_node_key', 'testing',           'target_node_key', 'dev_branch_group',  'edge_name', '退回开发',       'edge_type', 'reject'),
            -- 验收阶段连线
            JSON_OBJECT('source_node_key', 'accepting',         'target_node_key', 'ready_for_release', 'edge_name', '验收通过',       'edge_type', 'normal'),
            JSON_OBJECT('source_node_key', 'accepting',         'target_node_key', 'testing',           'edge_name', '验收不通过',     'edge_type', 'reject'),
            JSON_OBJECT('source_node_key', 'ready_for_release', 'target_node_key', 'completed',         'edge_name', '确认上线',       'edge_type', 'normal')
        ),
        'trigger_conditions', JSON_ARRAY(
            -- 开发分支全部完成后自动汇聚到待测试
            JSON_OBJECT(
                'node_key',         'dev_branch_group',
                'condition_type',   'all_branches_done',
                'condition_config', JSON_OBJECT(
                    'required_status',  'completed',
                    'auto_transition',  1,
                    'target_node_key',  'pending_test'
                )
            ),
            -- 测试中节点：子任务全部完成时高亮提示（不自动流转，由测试人员手动确认）
            JSON_OBJECT(
                'node_key',         'testing',
                'condition_type',   'all_children_status',
                'condition_config', JSON_OBJECT(
                    'child_types',      JSON_ARRAY('task'),
                    'required_status',  'completed',
                    'auto_transition',  0,
                    'target_node_key',  'accepting'
                )
            )
        ),
        'dynamic_roles', JSON_ARRAY(
            JSON_OBJECT('role_key', 'product_manager', 'role_name', '产品经理',     'role_type', 'custom', 'is_required', 0, 'sort_order', 1),
            JSON_OBJECT('role_key', 'tech_reviewer',   'role_name', '技术评审人',   'role_type', 'custom', 'is_required', 0, 'sort_order', 2),
            JSON_OBJECT('role_key', 'frontend_dev',    'role_name', '前端开发',     'role_type', 'branch', 'is_required', 1, 'sort_order', 3),
            JSON_OBJECT('role_key', 'backend_dev',     'role_name', '后端开发',     'role_type', 'branch', 'is_required', 1, 'sort_order', 4),
            JSON_OBJECT('role_key', 'tester',          'role_name', '测试人员',     'role_type', 'custom', 'is_required', 1, 'sort_order', 5)
        )
    ),
    update_by = 'system',
    update_time = NOW()
WHERE template_name = '标准软件研发流程'
  AND entity_type = 'requirement'
  AND is_system = 1
  AND del_flag = 0;
