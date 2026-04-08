import request from '@/utils/request'

/**
 * 获取实体当前工作流状态（含可用操作和分支状态）
 * @param {object} params - { entity_type, entity_id }
 */
export const getEntityWorkflowState = (params) =>
  request({ url: '/api/workflow/transition/state', method: 'get', params })

/**
 * 为实体初始化工作流状态
 * @param {object} params - { entity_type, entity_id, workflow_id }
 */
export const initEntityWorkflow = (params) =>
  request({ url: '/api/workflow/transition/init', method: 'post', params })

/**
 * 手动状态流转
 * @param {object} data - { entity_type, entity_id, target_node_id, remark }
 */
export const manualTransition = (data) =>
  request({ url: '/api/workflow/transition/transition', method: 'post', data })

/**
 * 初始化分支组的分支执行状态
 * @param {object} params - { entity_type, entity_id, branch_group_id }
 */
export const initBranchStates = (params) =>
  request({ url: '/api/workflow/transition/branch/init', method: 'post', params })

/**
 * 更新分支执行状态
 * @param {object} data - { entity_type, entity_id, branch_node_id, branch_status }
 */
export const updateBranchStatus = (data) =>
  request({ url: '/api/workflow/transition/branch/update', method: 'post', data })

/**
 * 获取实体的流转日志列表
 * @param {object} params - { entity_type, entity_id, page, page_size }
 */
export const getTransitionLogs = (params) =>
  request({ url: '/api/workflow/transition/logs', method: 'get', params })
