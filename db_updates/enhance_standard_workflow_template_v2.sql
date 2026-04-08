-- ============================================================
-- 强化"标准软件研发流程"工作流模板
-- 增加：回滚边（reject类型）、自动触发条件、节点角色绑定
-- 执行前提：已存在 template_name='标准软件研发流程' 的模板记录
-- ============================================================

UPDATE wf_workflow_template
SET
    template_desc = '适用于常规软件项目的完整研发工作流（含回退与自动触发条件）：草稿→待评审→待技术评审→开发中→测试中→待验收→准备上线→已完成',
    template_data = JSON_OBJECT(
        'nodes', JSON_ARRAY(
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
            JSON_OBJECT(
                'node_key',      'reviewing',
                'node_name',     '待评审',
                'node_type',     'normal',
                'node_category', 'active',
                'sort_order',    1,
                'position_x',    340,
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
                'position_x',    580,
                'position_y',    300,
                'node_config',   JSON_OBJECT('notify_on_enter', TRUE),
                'roles',         JSON_ARRAY(
                    JSON_OBJECT('role_key', 'tech_reviewer', 'role_name', '技术评审人', 'is_required', 0)
                )
            ),
            JSON_OBJECT(
                'node_key',      'developing',
                'node_name',     '开发中',
                'node_type',     'normal',
                'node_category', 'active',
                'sort_order',    3,
                'position_x',    820,
                'position_y',    300,
                'node_config',   JSON_OBJECT('notify_on_enter', TRUE),
                'roles',         JSON_ARRAY(
                    JSON_OBJECT('role_key', 'developer', 'role_name', '开发人员', 'is_required', 1)
                )
            ),
            JSON_OBJECT(
                'node_key',      'testing',
                'node_name',     '测试中',
                'node_type',     'normal',
                'node_category', 'active',
                'sort_order',    4,
                'position_x',    1060,
                'position_y',    300,
                'node_config',   JSON_OBJECT('notify_on_enter', TRUE),
                'roles',         JSON_ARRAY(
                    JSON_OBJECT('role_key', 'tester', 'role_name', '测试人员', 'is_required', 1)
                )
            ),
            JSON_OBJECT(
                'node_key',      'accepting',
                'node_name',     '待验收',
                'node_type',     'normal',
                'node_category', 'active',
                'sort_order',    5,
                'position_x',    1300,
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
                'sort_order',    6,
                'position_x',    1540,
                'position_y',    300,
                'node_config',   JSON_OBJECT('notify_on_enter', TRUE),
                'roles',         JSON_ARRAY()
            ),
            JSON_OBJECT(
                'node_key',      'completed',
                'node_name',     '已完成',
                'node_type',     'end',
                'node_category', 'terminal',
                'sort_order',    7,
                'position_x',    1780,
                'position_y',    300,
                'node_config',   JSON_OBJECT(),
                'roles',         JSON_ARRAY()
            )
        ),
        'edges', JSON_ARRAY(
            JSON_OBJECT('source_node_key', 'draft',             'target_node_key', 'reviewing',         'edge_name', '提交评审',     'edge_type', 'normal'),
            JSON_OBJECT('source_node_key', 'reviewing',         'target_node_key', 'tech_review',       'edge_name', '评审通过',     'edge_type', 'normal'),
            JSON_OBJECT('source_node_key', 'reviewing',         'target_node_key', 'draft',             'edge_name', '退回草稿',     'edge_type', 'reject'),
            JSON_OBJECT('source_node_key', 'tech_review',       'target_node_key', 'developing',        'edge_name', '技术评审通过', 'edge_type', 'normal'),
            JSON_OBJECT('source_node_key', 'tech_review',       'target_node_key', 'reviewing',         'edge_name', '重新评审',     'edge_type', 'reject'),
            JSON_OBJECT('source_node_key', 'developing',        'target_node_key', 'testing',           'edge_name', '提测',         'edge_type', 'normal'),
            JSON_OBJECT('source_node_key', 'testing',           'target_node_key', 'accepting',         'edge_name', '测试通过',     'edge_type', 'normal'),
            JSON_OBJECT('source_node_key', 'accepting',         'target_node_key', 'ready_for_release', 'edge_name', '验收通过',     'edge_type', 'normal'),
            JSON_OBJECT('source_node_key', 'accepting',         'target_node_key', 'testing',           'edge_name', '验收不通过',   'edge_type', 'reject'),
            JSON_OBJECT('source_node_key', 'ready_for_release', 'target_node_key', 'completed',         'edge_name', '确认上线',     'edge_type', 'normal')
        ),
        'trigger_conditions', JSON_ARRAY(
            JSON_OBJECT(
                'node_key',         'developing',
                'condition_type',   'all_children_status',
                'condition_config', JSON_OBJECT(
                    'child_types',     JSON_ARRAY('sub_requirement', 'task'),
                    'required_status', 'completed',
                    'auto_transition', 1,
                    'target_node_key', 'testing'
                )
            ),
            JSON_OBJECT(
                'node_key',         'testing',
                'condition_type',   'all_children_status',
                'condition_config', JSON_OBJECT(
                    'child_types',     JSON_ARRAY('test_case'),
                    'required_status', 'passed',
                    'auto_transition', 1,
                    'target_node_key', 'accepting'
                )
            )
        ),
        'dynamic_roles', JSON_ARRAY(
            JSON_OBJECT('role_key', 'product_manager', 'role_name', '产品经理',   'is_required', 0),
            JSON_OBJECT('role_key', 'tech_reviewer',   'role_name', '技术评审人', 'is_required', 0),
            JSON_OBJECT('role_key', 'developer',       'role_name', '开发人员',   'is_required', 1),
            JSON_OBJECT('role_key', 'tester',          'role_name', '测试人员',   'is_required', 1)
        )
    ),
    update_by = 'system',
    update_time = NOW()
WHERE template_name = '标准软件研发流程'
  AND entity_type = 'requirement'
  AND is_system = 1
  AND del_flag = 0;
