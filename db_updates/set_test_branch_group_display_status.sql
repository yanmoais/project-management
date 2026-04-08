-- 为所有工作流实例中的 test_branch_group 节点设置 display_status = testing
-- 作用：当实体（需求）流转到测试角色配置分支组时，自动将实体可见状态更新为"测试中"（testing）
-- 依赖：workflow_transition_service._do_transition 读取 node_config.display_status
-- 注意：JSON_SET 对 NULL 列无效，直接赋值整个 JSON 对象
UPDATE wf_workflow_node
SET node_config = '{"display_status": "testing"}'
WHERE node_key = 'test_branch_group'
  AND del_flag = 0;
