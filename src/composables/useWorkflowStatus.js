/**
 * 工作流需求状态选项 Composable
 * 提供基于工作流节点的动态状态选项加载与缓存能力
 * 采用模块级单例缓存，跨组件实例共享，避免重复请求
 * 可被需求管理、子需求管理、测试用例等任意模块复用
 */

import { reactive } from 'vue'
import { resolveWorkflow, getWorkflowFullData } from '@/api/WorkflowMgt/workflowApi'
import { REQUIREMENT_STATUS_MAP } from '@/utils/constants'

/**
 * 固定终止态：不依赖工作流定义，始终作为保底选项追加至列表末尾
 * 导出供外部直接使用
 */
export const WORKFLOW_TERMINAL_STATUSES = [
  { label: '已回滚', value: 'rolled_back' },
  { label: '已关闭', value: 'closed' },
  { label: '已暂停', value: 'suspended' }
]

/** * 静态全量回退选项：将 REQUIREMENT_STATUS_MAP 转为选项数组
 * 当项目未配置工作流时，使用此全量静态常量作为回退
 */
const STATIC_STATUS_OPTIONS = Object.entries(REQUIREMENT_STATUS_MAP).map(
  ([value, label]) => ({ label, value })
)

/** * 模块级单例缓存（reactive Map<projectId, Array<{label, value}>>）
 * 所有调用 useWorkflowStatus() 的组件共享同一份缓存
 * 使用 reactive() 保证 Vue 模板中读取时自动追踪依赖，写入后触发重渲染
 */
const _statusCache = reactive(new Map())
/**
 * 全量节点标签缓存（模块级单例，Map<projectId, Map<nodeKey, nodeLabel>>）
 * 包含所有节点类型（含 start/end/branch_group/branch），仅用于 lookupStatusLabel 标签查找
 * 与 _statusCache 的区别：_statusCache 只保留 normal 节点，用于下拉选项
 */
const _allNodeLabelsCache = new Map()
/**
 * 项目→空间 映射（模块级单例，跨组件共享）
 * 调用方通过 registerProjectSpaces 批量注册，
 * loadStatusOptions 在未显式传入 spaceId 时自动查找，避免后端额外查询
 */
const _projectSpaceMap = new Map()
/**
 * 工作流需求状态选项 Composable
 *
 * 返回以下方法：
 *   statusCache          — 原始缓存 Map，供特殊场景直接访问
 *   loadStatusOptions    — 异步加载指定项目的工作流状态并写入缓存
 *   getStatusOptions     — 同步从缓存读取状态选项数组
 *   toStatusMap          — 将选项数组转为 { value: label } 对象（兼容 v-for="(label, key)"）
 *   lookupStatusLabel    — 按状态值查找中文标签
 */
export function useWorkflowStatus() {
  const statusCache = _statusCache

  /**
   * 批量注册项目与空间的映射关系
   * 调用方在拉取项目列表后一次性注册，后续 loadStatusOptions 即可自动传入 space_id
   * Args:
   *   projects (Array<{project_id, space_id}>): 项目对象数组
   */
  const registerProjectSpaces = (projects) => {
    if (!Array.isArray(projects)) return
    projects.forEach(p => {
      if (p.project_id && p.space_id) {
        _projectSpaceMap.set(p.project_id, p.space_id)
      }
    })
  }

  /**
   * 异步加载指定项目对应工作流的节点状态，并写入缓存
   * 若无对应工作流或请求失败，回退为固定终止态列表
   * Args:
   *   projectId (number): 项目ID
   *   spaceId (number|null): 空间ID，可选，用于级联查找空间级工作流
   * Returns:
   *   Promise<Array<{label: string, value: string}>>
   */
  const loadStatusOptions = async (projectId, spaceId = null) => {
    if (!projectId) return [...STATIC_STATUS_OPTIONS]
    // 命中缓存直接返回，避免重复请求
    if (statusCache.has(projectId)) return statusCache.get(projectId)
    // 未显式传入 spaceId 时，从 projectSpaceMap 自动查找
    if (!spaceId && _projectSpaceMap.has(projectId)) {
      spaceId = _projectSpaceMap.get(projectId)
    }
    try {
      const resolveRes = await resolveWorkflow({
        entity_type: 'requirement',
        project_id: projectId,
        ...(spaceId ? { space_id: spaceId } : {})
      })
      if (resolveRes.code !== 200 || !resolveRes.data?.workflow_id) {
        // 项目未配置工作流，回退到完整静态常量
        statusCache.set(projectId, [...STATIC_STATUS_OPTIONS])
        return statusCache.get(projectId)
      }
      const fullRes = await getWorkflowFullData(resolveRes.data.workflow_id)
      if (fullRes.code !== 200 || !fullRes.data?.nodes) {
        // 工作流详情获取失败，回退到完整静态常量
        statusCache.set(projectId, [...STATIC_STATUS_OPTIONS])
        return statusCache.get(projectId)
      }
      // 缓存所有节点标签（含 branch_group/branch），供 lookupStatusLabel 查找
      const allNodes = fullRes.data.nodes || []
      const labelMap = new Map()
      allNodes.forEach(n => labelMap.set(n.node_key, n.node_name))
      _allNodeLabelsCache.set(projectId, labelMap)

      // 仅保留 normal 节点作为下拉选项，branch_group/branch 不作为需求流程状态展示
      const nodes = allNodes
        .filter(n => n.node_type === 'normal')
        .map(n => ({ label: n.node_name, value: n.node_key }))
      // 固定终止态：工作流中已有的不重复追加
      const existingKeys = new Set(nodes.map(n => n.value))
      const extra = WORKFLOW_TERMINAL_STATUSES.filter(s => !existingKeys.has(s.value))
      const result = [...nodes, ...extra]
      statusCache.set(projectId, result)
      return result
    } catch (e) {
      console.warn('加载工作流状态选项失败，降级为静态常量:', e)
      statusCache.set(projectId, [...STATIC_STATUS_OPTIONS])
      return statusCache.get(projectId)
    }
  }

  /**
   * 同步从缓存获取指定项目的状态选项（未缓存时返回固定终止态列表）
   * Args:
   *   projectId (number|null): 项目ID
   * Returns:
   *   Array<{label: string, value: string}>
   */
  const getStatusOptions = (projectId) => {
    if (!projectId) return [...STATIC_STATUS_OPTIONS]
    return statusCache.get(projectId) || [...STATIC_STATUS_OPTIONS]
  }

  /**
   * 将状态选项数组转为 { value: label } 对象，兼容 v-for="(label, key)" 模板语法
   * Args:
   *   options (Array<{label, value}>): 状态选项数组
   * Returns:
   *   Object: { value: label, ... }
   */
  const toStatusMap = (options) =>
    Object.fromEntries((options || []).map(item => [item.value, item.label]))

  /**
   * 按状态值查找对应中文标签
   * 查找顺序：指定项目缓存 → 全局缓存 → 固定终止态 → 原始值
   * Args:
   *   status (string): 状态值（如 'draft'、'developing'）
   *   projectId (number|null): 优先从此项目缓存查找（可选）
   * Returns:
   *   string: 中文标签，未找到则返回原始 status
   */
  const lookupStatusLabel = (status, projectId = null) => {
    if (!status) return ''
    // 优先从全量节点标签缓存查找（包含 branch_group/branch 等所有节点类型）
    if (projectId && _allNodeLabelsCache.has(projectId)) {
      const label = _allNodeLabelsCache.get(projectId).get(status)
      if (label) return label
    }
    for (const labelMap of _allNodeLabelsCache.values()) {
      const label = labelMap.get(status)
      if (label) return label
    }
    // 再从下拉选项缓存查找
    if (projectId && statusCache.has(projectId)) {
      const found = statusCache.get(projectId).find(o => o.value === status)
      if (found) return found.label
    }
    // 跨所有缓存全局搜索
    for (const options of statusCache.values()) {
      const found = options.find(o => o.value === status)
      if (found) return found.label
    }
    // 最终降级：固定终止态；仍未命中返回空串，由调用方决定兜底展示
    const terminal = WORKFLOW_TERMINAL_STATUSES.find(s => s.value === status)
    return terminal ? terminal.label : ''
  }

  return { statusCache, loadStatusOptions, getStatusOptions, toStatusMap, lookupStatusLabel, registerProjectSpaces }
}
