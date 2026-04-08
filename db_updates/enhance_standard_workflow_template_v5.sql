-- ============================================================
-- 标准软件研发流程模板 v5：修正触发条件结构，补充要求状态字段
-- 执行时间：2026-03-30
-- 变更说明：
--   修正 trigger_conditions 中 condition_config 的字段结构：
--     1. 将 auto_transition、target_node_key 从 condition_config 内部
--        移至条件对象顶层（与后端 collectTriggerConditions 格式对齐）
--     2. 在 condition_config 内补充 required_status='completed' 和
--        exclude_branches=[] 两个必要字段
--   修复后，前端节点配置面板「要求状态」下拉框将正确默认显示「已完成」
-- 执行前提：已存在 template_name='标准软件研发流程' 的模板记录
-- ============================================================

UPDATE wf_workflow_template
SET
    template_data = JSON_SET(
        template_data,
        '$.trigger_conditions',
        JSON_ARRAY(
            -- 开发分支组：所有分支完成后自动汇聚到"待测试"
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
            -- 测试分支组：所有分支完成后自动汇聚到"待验收"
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
        )
    ),
    update_by = 'system',
    update_time = NOW()
WHERE template_name = '标准软件研发流程'
  AND entity_type = 'requirement'
  AND is_system = 1
  AND del_flag = 0;
