import request from '@/utils/request'

/**
 * 获取发版计划列表（分页+多条件筛选）
 * @param {object} params - 筛选参数
 */
export const getReleaseList = (params) =>
  request({ url: '/api/quality/release/list', method: 'get', params })

/**
 * 一次性获取各状态版本计数（供左侧导航栏徽标展示）
 * @param {object} params - 可选筛选参数，如 project_id
 */
export const getReleaseStatusCounts = (params) =>
  request({ url: '/api/quality/release/status-counts', method: 'get', params })

/**
 * 创建发版计划
 * @param {object} data - 发版计划创建数据
 */
export const createRelease = (data) =>
  request({ url: '/api/quality/release/create', method: 'post', data })

/**
 * 获取发版计划详情
 * @param {number} releaseId - 发版计划ID
 */
export const getReleaseDetail = (releaseId) =>
  request({ url: `/api/quality/release/${releaseId}`, method: 'get' })

/**
 * 更新发版计划基本信息
 * @param {number} releaseId - 发版计划ID
 * @param {object} data - 更新数据
 */
export const updateRelease = (releaseId, data) =>
  request({ url: `/api/quality/release/${releaseId}`, method: 'put', data })

/**
 * 删除发版计划（逻辑删除，仅 draft/cancelled 状态可删）
 * @param {number} releaseId - 发版计划ID
 */
export const deleteRelease = (releaseId) =>
  request({ url: `/api/quality/release/${releaseId}`, method: 'delete' })

/**
 * 变更发版计划状态（状态机流转）
 * @param {number} releaseId - 发版计划ID
 * @param {object} data - { to_status, remark }
 */
export const changeReleaseStatus = (releaseId, data) =>
  request({ url: `/api/quality/release/${releaseId}/status`, method: 'put', data })

/**
 * 获取版本关联的需求列表
 * @param {number} releaseId - 发版计划ID
 */
export const getReleaseRequirements = (releaseId) =>
  request({ url: `/api/quality/release/${releaseId}/requirements`, method: 'get' })

/**
 * 批量向版本中添加需求
 * @param {number} releaseId - 发版计划ID
 * @param {object} data - { requirements: [...] }
 */
export const addRequirementsToRelease = (releaseId, data) =>
  request({ url: `/api/quality/release/${releaseId}/requirements`, method: 'post', data })

/**
 * 更新版本内需求的纳入状态/回滚标记等
 * @param {number} releaseId - 发版计划ID
 * @param {number} id - 关联记录ID
 * @param {object} data - 更新数据
 */
export const updateReleaseRequirement = (releaseId, id, data) =>
  request({ url: `/api/quality/release/${releaseId}/requirements/${id}`, method: 'put', data })

/**
 * 从版本中移除需求关联
 * @param {number} releaseId - 发版计划ID
 * @param {number} id - 关联记录ID
 */
export const removeReleaseRequirement = (releaseId, id) =>
  request({ url: `/api/quality/release/${releaseId}/requirements/${id}`, method: 'delete' })

/**
 * 发起回滚操作
 * @param {number} releaseId - 发版计划ID
 * @param {object} data - 回滚操作数据
 */
export const executeRollback = (releaseId, data) =>
  request({ url: `/api/quality/release/${releaseId}/rollback`, method: 'post', data })

/**
 * 获取版本回滚历史记录
 * @param {number} releaseId - 发版计划ID
 */
export const getRollbackHistory = (releaseId) =>
  request({ url: `/api/quality/release/${releaseId}/rollback/history`, method: 'get' })

/**
 * 获取版本生命周期时间线（状态变更日志）
 * @param {number} releaseId - 发版计划ID
 */
export const getReleaseTimeline = (releaseId) =>
  request({ url: `/api/quality/release/${releaseId}/timeline`, method: 'get' })

/**
 * 获取版本统计数据（需求完成率、缺陷密度等）
 * @param {number} releaseId - 发版计划ID
 */
export const getReleaseStatistics = (releaseId) =>
  request({ url: `/api/quality/release/${releaseId}/statistics`, method: 'get' })

/**
 * 获取项目下各版本横向对比统计数据
 * @param {number} projectId - 项目ID
 * @param {object} params - 查询参数
 */
export const getProjectVersionComparison = (projectId, params) =>
  request({ url: `/api/quality/release/project/${projectId}/stats`, method: 'get', params })

/**
 * 获取项目下可被纳入版本的需求列表
 * @param {object} params - { project_id, req_type }
 */
export const getAvailableRequirements = (params) =>
  request({ url: '/api/quality/release/available-requirements', method: 'get', params })
