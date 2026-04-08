import request from '@/utils/request'

/**
 * 获取工时总览（空间级）— 视图一
 * 包含全局汇总卡片 + 各项目工时分布（含缺陷修复占比）
 * @param {object} params - 可选过滤参数：{ date_start, date_end }
 * @returns {{ summary, projects }}
 */
export const getSpaceOverview = (params) =>
  request({ url: '/api/quality/cost/space-overview', method: 'get', params })

/**
 * 获取项目级成本仪表盘（视图一下钻）
 * 包含汇总卡片 + TOP5成员 + 工时类型分布
 * @param {number} projectId - 项目ID
 * @param {object} params    - 可选过滤参数：{ date_start, date_end }
 * @returns {{ summary, top5_members, work_type_distribution }}
 */
export const getProjectDashboard = (projectId, params) =>
  request({ url: `/api/quality/cost/project/${projectId}/dashboard`, method: 'get', params })

/**
 * 获取需求层级工时树（视图二）
 * 父需求→子需求→子任务的树形结构，含计划/实际工期偏差
 * @param {number} projectId - 项目ID
 * @param {object} params    - 可选过滤参数：{ date_start, date_end }
 * @returns {Array} 树形需求列表
 */
export const getRequirementTreeEffort = (projectId, params) =>
  request({ url: `/api/quality/cost/project/${projectId}/requirement-tree`, method: 'get', params })

/**
 * 获取版本工时分析列表（视图三）
 * 含计划/实际工期对比、工时汇总、需求完成率
 * @param {number} projectId - 项目ID
 * @param {object} params    - 可选过滤参数：{ date_start, date_end }
 * @returns {Array} 各版本工时明细列表
 */
export const getReleaseEffortList = (projectId, params) =>
  request({ url: `/api/quality/cost/project/${projectId}/release-effort`, method: 'get', params })

/**
 * 获取成员工时明细列表（视图四）
 * 含昵称、角色、主要工时类型、工时占比
 * @param {number} projectId - 项目ID
 * @param {object} params    - 可选过滤参数：{ date_start, date_end }
 * @returns {Array} 成员工时明细列表（按工时降序）
 */
export const getMemberEffortList = (projectId, params) =>
  request({ url: `/api/quality/cost/project/${projectId}/member-effort`, method: 'get', params })

/**
 * 获取缺陷工时专项分析（视图五——质量专项）
 * 总量汇总 + 按严重程度分布
 * @param {number} projectId - 项目ID
 * @param {object} params    - 可选过滤参数：{ date_start, date_end }
 * @returns {{ summary, by_severity }}
 */
export const getDefectEffortAnalysis = (projectId, params) =>
  request({ url: `/api/quality/cost/project/${projectId}/defect-effort`, method: 'get', params })

/**
 * 获取测试工时专项分析（视图五——质量专项）
 * 总量汇总 + 按测试计划分布 + 用例通过率
 * @param {number} projectId - 项目ID
 * @param {object} params    - 可选过滤参数：{ date_start, date_end }
 * @returns {{ summary, by_plan }}
 */
export const getTestEffortAnalysis = (projectId, params) =>
  request({ url: `/api/quality/cost/project/${projectId}/test-effort`, method: 'get', params })

/**
 * 获取工期偏差分析（视图二辅助数据）
 * @param {object} params - 过滤参数：{ project_id, date_start, date_end }
 * @returns {Array} 工期偏差分析列表
 */
export const getDurationAnalysis = (params) =>
  request({ url: '/api/quality/cost/duration-analysis', method: 'get', params })
