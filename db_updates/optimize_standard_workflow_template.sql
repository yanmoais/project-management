-- ============================================================
-- 模板库数据优化：模板一（标准软件研发流程）
-- 执行时间：2026-03-27
-- 目标：将流程调整为
-- 草稿 -> 待评审 -> 待技术评审 -> 开发中 -> 测试中 -> 待验收 -> 准备上线 -> 已完成
-- ============================================================

UPDATE wf_workflow_template
SET
    template_desc = '适用于常规软件项目的标准研发工作流：草稿→待评审→待技术评审→开发中→测试中→待验收→准备上线→已完成',
    template_data = JSON_OBJECT(
        'nodes', JSON_ARRAY(
            JSON_OBJECT('node_key', 'draft', 'node_name', '草稿', 'node_type', 'start', 'node_category', 'initial', 'sort_order', 0, 'position_x', 100, 'position_y', 300, 'node_config', JSON_OBJECT()),
            JSON_OBJECT('node_key', 'reviewing', 'node_name', '待评审', 'node_type', 'normal', 'node_category', 'active', 'sort_order', 1, 'position_x', 280, 'position_y', 300, 'node_config', JSON_OBJECT('notify_on_enter', true)),
            JSON_OBJECT('node_key', 'tech_review', 'node_name', '待技术评审', 'node_type', 'normal', 'node_category', 'active', 'sort_order', 2, 'position_x', 460, 'position_y', 300, 'node_config', JSON_OBJECT('notify_on_enter', true)),
            JSON_OBJECT('node_key', 'developing', 'node_name', '开发中', 'node_type', 'normal', 'node_category', 'active', 'sort_order', 3, 'position_x', 640, 'position_y', 300, 'node_config', JSON_OBJECT()),
            JSON_OBJECT('node_key', 'testing', 'node_name', '测试中', 'node_type', 'normal', 'node_category', 'active', 'sort_order', 4, 'position_x', 820, 'position_y', 300, 'node_config', JSON_OBJECT()),
            JSON_OBJECT('node_key', 'accepting', 'node_name', '待验收', 'node_type', 'normal', 'node_category', 'active', 'sort_order', 5, 'position_x', 1000, 'position_y', 300, 'node_config', JSON_OBJECT()),
            JSON_OBJECT('node_key', 'ready_for_release', 'node_name', '准备上线', 'node_type', 'normal', 'node_category', 'active', 'sort_order', 6, 'position_x', 1180, 'position_y', 300, 'node_config', JSON_OBJECT()),
            JSON_OBJECT('node_key', 'completed', 'node_name', '已完成', 'node_type', 'end', 'node_category', 'terminal', 'sort_order', 7, 'position_x', 1360, 'position_y', 300, 'node_config', JSON_OBJECT())
        ),
        'edges', JSON_ARRAY(
            JSON_OBJECT('source', 'draft', 'target', 'reviewing', 'label', '提交评审', 'edge_type', 'normal'),
            JSON_OBJECT('source', 'reviewing', 'target', 'tech_review', 'label', '评审通过', 'edge_type', 'normal'),
            JSON_OBJECT('source', 'tech_review', 'target', 'developing', 'label', '技术评审通过', 'edge_type', 'normal'),
            JSON_OBJECT('source', 'developing', 'target', 'testing', 'label', '提测', 'edge_type', 'normal'),
            JSON_OBJECT('source', 'testing', 'target', 'accepting', 'label', '测试通过', 'edge_type', 'normal'),
            JSON_OBJECT('source', 'accepting', 'target', 'ready_for_release', 'label', '验收通过', 'edge_type', 'normal'),
            JSON_OBJECT('source', 'ready_for_release', 'target', 'completed', 'label', '上线完成', 'edge_type', 'normal')
        ),
        'dynamic_roles', JSON_ARRAY(
            JSON_OBJECT('role_key', 'developer', 'role_name', '开发人员', 'role_type', 'custom', 'is_required', 1, 'sort_order', 1),
            JSON_OBJECT('role_key', 'tester', 'role_name', '测试人员', 'role_type', 'custom', 'is_required', 1, 'sort_order', 2),
            JSON_OBJECT('role_key', 'tech_reviewer', 'role_name', '技术评审人', 'role_type', 'custom', 'is_required', 0, 'sort_order', 3)
        ),
        'trigger_conditions', JSON_ARRAY()
    ),
    update_by = 'system',
    update_time = NOW()
WHERE template_name = '标准软件研发流程'
  AND entity_type = 'requirement'
  AND is_system = 1
  AND del_flag = 0;
