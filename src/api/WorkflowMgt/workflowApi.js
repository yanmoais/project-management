import request from '@/utils/request'

/**
 * 获取工作流定义列表（分页+条件筛选）
 * @param {object} params - 筛选参数
 */
export const getWorkflowList = (params) =>
  request({ url: '/api/workflow/list', method: 'get', params })

/**
 * 获取工作流定义详情
 * @param {number} workflowId - 工作流ID
 */
export const getWorkflowDetail = (workflowId) =>
  request({ url: `/api/workflow/detail/${workflowId}`, method: 'get' })

/**
 * 创建工作流定义
 * @param {object} data - 创建参数
 */
export const createWorkflow = (data) =>
  request({ url: '/api/workflow/create', method: 'post', data })

/**
 * 更新工作流定义
 * @param {object} data - 更新参数（包含 workflow_id）
 */
export const updateWorkflow = (data) =>
  request({ url: '/api/workflow/update', method: 'put', data })

/**
 * 删除工作流（逻辑删除）
 * @param {number} workflowId - 工作流ID
 */
export const deleteWorkflow = (workflowId) =>
  request({ url: `/api/workflow/delete/${workflowId}`, method: 'delete' })

/**
 * 获取工作流完整数据（节点+连线+角色+触发条件）
 * @param {number} workflowId - 工作流ID
 */
export const getWorkflowFullData = (workflowId) =>
  request({ url: `/api/workflow/full/${workflowId}`, method: 'get' })

/**
 * 保存工作流完整数据（全量覆盖）
 * @param {object} data - { workflow_id, nodes, edges, dynamic_roles, trigger_conditions }
 */
export const saveWorkflowFullData = (data) =>
  request({ url: '/api/workflow/full/save', method: 'post', data })

/**
 * 从模板创建工作流
 * @param {object} data - { template_id, workflow_name, scope_type, space_id, project_id }
 */
export const createFromTemplate = (data) =>
  request({ url: '/api/workflow/from-template', method: 'post', data })

/**
 * 获取工作流模板列表
 * @param {object} params - { entity_type }
 */
export const getTemplateList = (params) =>
  request({ url: '/api/workflow/templates', method: 'get', params })

/**
 * 获取模板详情
 * @param {number} templateId - 模板ID
 */
export const getTemplateDetail = (templateId) =>
  request({ url: `/api/workflow/templates/${templateId}`, method: 'get' })

/**
 * 级联查找可用工作流
 * @param {object} params - { entity_type, project_id, space_id }
 */
export const resolveWorkflow = (params) =>
  request({ url: '/api/workflow/resolve', method: 'get', params })

/**
 * 获取所有动态角色字段定义（跨工作流去重合并）
 * @param {object} params - { space_id?: number }
 */
export const getDynamicRoleFields = (params) =>
  request({ url: '/api/workflow/dynamic-role-fields', method: 'get', params })

/**
 * 获取工作流的动态角色列表
 * @param {number} workflowId - 工作流ID
 */
export const getWorkflowRoles = (workflowId) =>
  request({ url: `/api/workflow/roles/${workflowId}`, method: 'get' })

/**
 * 获取实体的角色人员分配列表
 * @param {object} params - { entity_type, entity_id }
 */
export const getEntityRoleAssignments = (params) =>
  request({ url: '/api/workflow/role-assignments', method: 'get', params })

/**
 * 为实体分配角色人员
 * @param {object} data - { entity_type, entity_id, role_id, role_key, user_id, user_name }
 */
export const assignRole = (data) =>
  request({ url: '/api/workflow/role-assignments/assign', method: 'post', data })

/**
 * 批量分配角色人员
 * @param {object} data - { entity_type, entity_id, assignments: [...] }
 */
export const batchAssignRoles = (data) =>
  request({ url: '/api/workflow/role-assignments/batch', method: 'post', data })

/**
 * 删除角色分配记录
 * @param {number} assignmentId - 分配记录ID
 */
export const removeRoleAssignment = (assignmentId) =>
  request({ url: `/api/workflow/role-assignments/${assignmentId}`, method: 'delete' })

/**
 * 更新指定角色下的全部人员（整体替换）
 * @param {object} data - { entity_type, entity_id, role_key, user_ids, user_names }
 */
export const updateRoleUsers = (data) =>
  request({ url: '/api/workflow/role-assignments/update-users', method: 'put', data })
