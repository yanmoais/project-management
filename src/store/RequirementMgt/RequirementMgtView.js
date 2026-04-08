import { defineStore } from 'pinia'
import {
  getRequirementList,
  getSubRequirementList,
  createRequirement,
  updateRequirement,
  deleteRequirement,
  deleteSubRequirement,
  updateSubRequirement,
  getTaskList,
  getProjectList,
  getModuleList,
  getRequirementStatistics,
  toggleFollow,
  toggleFollowSubRequirement,
  getReleasePlanList,
  getRequirementDetail
} from '@/api/RequirementMgt/RequirementMgtView'
import { REQUIREMENT_STATUS_PROGRESS_MAP } from '@/utils/constants'

export const useRequirementMgtViewStore = defineStore('RequirementMgtView', {
  state: () => ({
    loading: false,
    data: [],         // 需求列表数据
    total: 0,         // 总条数
    currentPage: 1,   // 当前页
    pageSize: 100,    // 每页显示条数
    viewMode: 'list', // 视图模式: list | card
    selectedRows: [], // 已选中的行
    filters: {
      type: '',
      status: '',
      priority: '',
      assignee: '',
      start_date: '',
      end_date: '',
      project_id: null,
      is_followed: false,
      is_recent: false,
      only_parents: false,
      filter_status: '' // KPI 点击快捷筛选
    },
    // 需求统计数据（各分类数量）
    statistics: {
      all: 0,
      unclassified: 0,
      product: 0,
      tech: 0,
      bug: 0,
      follow: 0,
      projects: []
    },
    // 高级筛选参数（独立于列表筛选栏，不映射到 UI 上）
    advancedFilters: {},
    // 创建/编辑弹窗所需的下拉选项数据
    projectOptions: [],          // 项目列表
    moduleOptions: [],           // 模块列表
    releasePlanOptions: [],      // 发版计划列表
    parentRequirementOptions: [], // 父需求搜索结果
    loadingParentReqs: false,    // 父需求远程搜索加载状态
  }),
  actions: {

    // ─── 列表数据 ────────────────────────────────────────────────────────────

    /**
     * 拉取需求列表数据，支持分页与筛选
     */
    async fetchData() {
      this.loading = true
      try {
        const params = {
          page: this.currentPage,
          page_size: this.pageSize,
          ...this.filters,
          ...this.advancedFilters  // 高级筛选参数覆盖（优先级更高）
        }
        // 负责人字段映射
        if (params.assignee) {
          params.assignee_id = params.assignee
          delete params.assignee
        }
        // 时间范围快捷选项解析
        if (params.timeRange) {
          const now = new Date()
          let start = new Date()
          let end = new Date()
          if (params.timeRange === 'week') {
            const day = now.getDay() || 7
            start.setDate(now.getDate() - day + 1)
            end.setDate(start.getDate() + 6)
          } else if (params.timeRange === 'month') {
            start.setDate(1)
            end = new Date(start.getFullYear(), start.getMonth() + 1, 0)
          }
          const formatDate = (date) => {
            const year = date.getFullYear()
            const month = String(date.getMonth() + 1).padStart(2, '0')
            const day = String(date.getDate()).padStart(2, '0')
            return `${year}-${month}-${day}`
          }
          params.start_date = formatDate(start)
          params.end_date = formatDate(end)
          delete params.timeRange
        }
        // 清除空值，不传给后端
        Object.keys(params).forEach(key => {
          if (params[key] === '' || params[key] === null || params[key] === undefined || params[key] === false) {
            if (key === 'only_parents' && params[key] === false) {
              delete params[key]
            } else if (key !== 'only_parents') {
              delete params[key]
            }
          }
        })
        const res = await getRequirementList(params)
        if (res.code === 200) {
          this.data = res.data.items || []
          this.total = res.data.total
        }
      } catch (error) {
        console.error('获取需求列表失败:', error)
      } finally {
        this.loading = false
      }
    },

    /**
     * 设置单个筛选项
     * @param {string} key - 筛选字段名
     * @param {*} value - 筛选值
     */
    setFilter(key, value) {
      this.filters[key] = value
    },

    /**
     * 清除所有筛选条件（不触发请求）
     */
    clearFilters() {
      this.filters = {
        type: '',
        status: '',
        priority: '',
        assignee: '',
        start_date: '',
        end_date: '',
        project_id: null,
        is_followed: false,
        is_recent: false,
        only_parents: false
      }
      this.advancedFilters = {}
    },

    /**
     * 设置高级筛选参数（不影响列表筛选栏 UI）
     * @param {Object} filters - 高级筛选键值对
     */
    setAdvancedFilters(filters) {
      this.advancedFilters = filters
    },

    /**
     * 清除高级筛选参数
     */
    clearAdvancedFilters() {
      this.advancedFilters = {}
    },

    /**
     * 重置筛选条件并重新拉取列表
     */
    resetFilters() {
      this.clearFilters()
      this.fetchData()
    },

    /**
     * 切换视图模式
     * @param {string} mode - 视图模式，'list' | 'card' | 'group'
     */
    changeViewMode(mode) {
      this.viewMode = mode
    },

    /**
     * 处理表格多选变化
     * @param {Array} rows - 当前选中的行数据数组
     */
    handleSelectionChange(rows) {
      this.selectedRows = rows
    },

    // ─── 统计数据 ────────────────────────────────────────────────────────────

    /**
     * 拉取需求各分类统计数量
     * @returns {{ success: boolean }}
     */
    async fetchStatistics() {
      try {
        const res = await getRequirementStatistics()
        if (res.code === 200) {
          this.statistics = res.data
        }
        return { success: res.code === 200 }
      } catch (e) {
        console.error('获取需求统计数据失败:', e)
        return { success: false }
      }
    },

    // ─── 下拉选项数据 ─────────────────────────────────────────────────────────

    /**
     * 拉取项目列表，用于创建/编辑弹窗中的项目下拉
     */
    async fetchProjects() {
      try {
        const res = await getProjectList({ page: 1, page_size: 100 })
        if (res.rows) {
          this.projectOptions = res.rows
        } else if (res.code === 200) {
          this.projectOptions = res.data.items || res.data
        }
      } catch (e) {
        console.error('获取项目列表失败:', e)
      }
    },

    /**
     * 根据项目 ID 拉取对应的模块列表
     * @param {number|null} projectId - 项目 ID
     */
    async fetchModules(projectId) {
      if (!projectId) {
        this.moduleOptions = []
        return
      }
      try {
        const res = await getModuleList({ project_id: projectId })
        if (res.code === 200) {
          this.moduleOptions = Array.isArray(res.data) ? res.data : (res.data.items || [])
        }
      } catch (e) {
        console.error('获取模块列表失败:', e)
      }
    },

    /**
     * 根据项目 ID 拉取对应的发版计划列表
     * @param {number|null} projectId - 项目 ID
     */
    async fetchReleasePlans(projectId) {
      if (!projectId) {
        this.releasePlanOptions = []
        return
      }
      try {
        const res = await getReleasePlanList({ project_id: projectId, page: 1, page_size: 1000 })
        if (res && res.list) {
          this.releasePlanOptions = res.list
        } else if (res && Array.isArray(res)) {
          this.releasePlanOptions = res
        } else if (res && res.items) {
          this.releasePlanOptions = res.items
        } else if (res && res.data) {
          this.releasePlanOptions = res.data.list || res.data.items || (Array.isArray(res.data) ? res.data : [])
        } else {
          this.releasePlanOptions = []
        }
      } catch (e) {
        console.error('获取发版计划失败:', e)
      }
    },

    /**
     * 远程搜索父需求（供选择父需求的 el-select 使用）
     * @param {string} query - 搜索关键词
     */
    async fetchParentRequirements(query) {
      if (!query) {
        this.parentRequirementOptions = []
        return
      }
      this.loadingParentReqs = true
      try {
        const res = await getRequirementList({ page: 1, page_size: 20, search_term: query })
        if (res.code === 200) {
          this.parentRequirementOptions = res.data.items
        }
      } catch (e) {
        console.error('搜索父需求失败:', e)
      } finally {
        this.loadingParentReqs = false
      }
    },

    // ─── 辅助工具函数 ─────────────────────────────────────────────────────────

    /**
     * 在 store 数据树中根据 req_id 递归查找父需求行记录
     * @param {number|string} reqId - 需求 ID
     * @returns {object|null} 找到的需求对象，未找到返回 null
     */
    findItemInStore(reqId) {
      if (!reqId) return null
      const find = (nodes) => {
        for (const node of nodes) {
          if (node.req_id === reqId && !node.is_sub) return node
          if (node.children) {
            const found = find(node.children)
            if (found) return found
          }
        }
        return null
      }
      return find(this.data)
    },

    /**
     * 计算需求或子需求的完成进度百分比（支持递归子项计算）
     * - 父需求有后端返回的 progress 且子任务未加载时，直接取后端值
     * - 子项全加载后，取子需求+子任务的平均进度
     * @param {object} row - 需求行数据对象
     * @returns {number} 进度百分比（0-100）
     */
    getProgressPercentage(row) {
      const statusMap = REQUIREMENT_STATUS_PROGRESS_MAP
      const getItemProgress = (item) => {
        if (item.progress !== undefined) return item.progress
        const subChildren = item.children || []
        const subTasks = item.tasks || []
        if (subChildren.length + subTasks.length > 0) {
          return this.getProgressPercentage(item)
        }
        return statusMap[item.status] !== undefined ? statusMap[item.status] : 0
      }
      // 父需求：优先使用后端 progress（tasks 未加载时），避免因缺少子任务导致分母偏小
      if (!row.is_sub && row.progress !== undefined) {
        if (!row.tasks) return row.progress
      }
      const children = row.children || []
      const tasks = row.tasks || []
      const totalItems = children.length + tasks.length
      if (totalItems > 0) {
        const childrenProgress = children.reduce((acc, child) => acc + getItemProgress(child), 0)
        const tasksProgress = tasks.reduce((acc, task) => acc + getItemProgress(task), 0)
        return Math.round((childrenProgress + tasksProgress) / totalItems)
      }
      return getItemProgress(row)
    },

    // ─── CRUD ─────────────────────────────────────────────────────────────────

    /**
     * 新建需求
     * @param {object} payload - 需求表单数据
     * @returns {{ success: boolean, msg: string }}
     */
    async createItem(payload) {
      try {
        const res = await createRequirement(payload)
        if (res.code === 200) {
          this.fetchData()
          return { success: true, msg: '创建成功' }
        }
        return { success: false, msg: res.msg || '创建失败' }
      } catch (e) {
        return { success: false, msg: e.response?.data?.msg || e.message || '创建失败' }
      }
    },

    /**
     * 删除需求或子需求
     * @param {number|string} id - 需求 ID（子需求传纯数字 ID）
     * @param {boolean} isSub - 是否为子需求
     * @returns {{ success: boolean, msg: string }}
     */
    async deleteItem(id, isSub) {
      try {
        const deleteFunc = isSub ? deleteSubRequirement : deleteRequirement
        const res = await deleteFunc(id)
        if (res.code === 200) {
          this.fetchData()
          return { success: true, msg: '删除成功' }
        }
        return { success: false, msg: res.msg || '删除失败' }
      } catch (e) {
        return { success: false, msg: '删除失败' }
      }
    },

    // ─── 详情字段更新 ─────────────────────────────────────────────────────────

    /**
     * 更新需求或子需求状态
     * @param {object} detail - 当前详情对象
     * @param {string} newStatus - 新状态值
     * @returns {{ success: boolean, msg: string, newProgress?: number }}
     */
    async updateStatus(detail, newStatus) {
      try {
        let res
        if (detail.is_sub) {
          const subReqId = detail.sub_req_id || (typeof detail.req_id === 'string' ? detail.req_id.replace('sub_', '') : detail.req_id)
          res = await updateSubRequirement({ sub_req_id: subReqId, status: newStatus })
        } else {
          res = await updateRequirement({ req_id: detail.req_id, status: newStatus, title: detail.title, type: detail.type })
        }
        if (res.code === 200) {
          this.fetchData()
          return { success: true, msg: '状态更新成功', newProgress: REQUIREMENT_STATUS_PROGRESS_MAP[newStatus] }
        }
        return { success: false, msg: res.msg || '状态更新失败' }
      } catch (e) {
        return { success: false, msg: '状态更新失败' }
      }
    },

    /**
     * 行内快速编辑单个字段（父需求或子需求通用）
     * @param {object} detail - 当前详情对象
     * @param {string} field - 字段名
     * @param {*} value - 字段新值
     * @param {string} transferRemark - 转单说明（成员变更时可选）
     * @returns {{ success: boolean, msg: string }}
     */
    async updateField(detail, field, value, transferRemark) {
      try {
        const isSub = detail.is_sub || (typeof detail.req_id === 'string' && detail.req_id.startsWith('sub_'))
        let res
        // 构建请求数据，成员变更时附加转单说明
        const extra = {}
        if (transferRemark !== undefined && transferRemark !== null) {
          extra.transfer_remark = transferRemark
        }
        if (isSub) {
          const subReqId = detail.sub_req_id || parseInt(String(detail.req_id).replace('sub_', ''))
          res = await updateSubRequirement({ sub_req_id: subReqId, [field]: value, ...extra })
        } else {
          res = await updateRequirement({ req_id: detail.req_id, title: detail.title, type: detail.type, [field]: value, ...extra })
        }
        if (res.code === 200) {
          this.fetchData()
          return { success: true, msg: '更新成功' }
        }
        return { success: false, msg: res.msg || '更新失败' }
      } catch (e) {
        return { success: false, msg: '更新失败' }
      }
    },

    /**
     * 更新父需求进度值
     * @param {number} reqId - 父需求 ID
     * @param {number} val - 进度值（0-100）
     * @returns {{ success: boolean, msg: string }}
     */
    async updateProgress(reqId, val) {
      try {
        const res = await updateRequirement({ req_id: reqId, progress: val })
        if (res.code === 200) {
          return { success: true, msg: '进度更新成功' }
        }
        return { success: false, msg: res.msg || '进度更新失败' }
      } catch (e) {
        return { success: false, msg: '进度更新失败' }
      }
    },

    /**
     * 切换关注/取消关注状态
     * @param {object} detail - 当前详情对象
     * @returns {{ success: boolean, msg?: string, is_followed?: boolean }}
     */
    async toggleFollowItem(detail) {
      try {
        let res
        if (detail.is_sub) {
          const subId = detail.sub_req_id || (typeof detail.req_id === 'string' ? detail.req_id.replace('sub_', '') : detail.req_id)
          res = await toggleFollowSubRequirement(subId)
        } else {
          res = await toggleFollow(detail.req_id)
        }
        if (res.code === 200) {
          this.fetchData()
          this.fetchStatistics()
          return { success: true, is_followed: res.data.is_followed }
        }
        return { success: false, msg: res.msg || '操作失败' }
      } catch (e) {
        return { success: false, msg: '操作失败' }
      }
    },

    /**
     * 提交评论（追加到当前评论列表并保存）
     * @param {object} detail - 当前详情对象
     * @param {Array} existingComments - 当前已有评论数组
     * @param {string} content - 评论内容（富文本 HTML）
     * @param {string} userName - 当前用户昵称
     * @returns {{ success: boolean, msg?: string, newCommentsJson?: string }}
     */
    async submitComment(detail, existingComments, content, userName) {
      try {
        const newComment = {
          content,
          create_time: new Date().toISOString().replace('T', ' ').substring(0, 19),
          create_by: userName || '当前用户'
        }
        const currentComments = [...existingComments, newComment]
        const isSub = detail.is_sub ||
                      detail.type_category === 'sub_requirement' ||
                      (typeof detail.req_id === 'string' && detail.req_id.startsWith('sub_'))
        let res
        if (isSub) {
          let subId = detail.sub_req_id
          if (!subId && detail.req_id) {
            const reqIdStr = String(detail.req_id)
            subId = reqIdStr.startsWith('sub_') ? reqIdStr.replace('sub_', '') : reqIdStr
          }
          res = await updateSubRequirement({ sub_req_id: parseInt(subId), comments: JSON.stringify(currentComments) })
        } else {
          res = await updateRequirement({ req_id: detail.req_id, comments: JSON.stringify(currentComments) })
        }
        if (res && res.code === 200) {
          return { success: true, newCommentsJson: JSON.stringify(currentComments) }
        }
        return { success: false, msg: res?.msg || '提交评论失败' }
      } catch (e) {
        return { success: false, msg: '提交评论失败' }
      }
    },

    /**
     * 附件更新（上传或删除后传入新附件列表保存）
     * @param {object} detail - 当前详情对象
     * @param {Array} newAttachments - 新附件列表 [{ name, url }]
     * @returns {{ success: boolean, msg: string }}
     */
    async updateAttachment(detail, newAttachments) {
      try {
        const isSub = detail.is_sub ||
                      detail.type_category === 'sub_requirement' ||
                      (typeof detail.req_id === 'string' && detail.req_id.startsWith('sub_'))
        let res
        if (isSub) {
          let subId = detail.sub_req_id
          if (!subId && detail.req_id) {
            const reqIdStr = String(detail.req_id)
            subId = reqIdStr.startsWith('sub_') ? reqIdStr.replace('sub_', '') : reqIdStr
          }
          res = await updateSubRequirement({ sub_req_id: parseInt(subId), attachments: JSON.stringify(newAttachments) })
        } else {
          res = await updateRequirement({ req_id: detail.req_id, attachments: JSON.stringify(newAttachments) })
        }
        if (res && res.code === 200) {
          return { success: true, msg: '操作成功' }
        }
        return { success: false, msg: res?.msg || '操作失败' }
      } catch (e) {
        return { success: false, msg: '操作失败' }
      }
    },

    // ─── 详情加载 ─────────────────────────────────────────────────────────────

    /**
     * 预加载详情抽屉所需的子需求和子任务数据，并同步更新列表行的进度信息
     * @param {object} row - 当前打开详情的需求行对象
     * @returns {{ success: boolean, children: Array, tasks: Array }}
     */
    async loadSubItemsForDetail(row) {
      try {
        const isSub = row.is_sub
        const id = isSub ? (row.sub_req_id || String(row.req_id).replace('sub_', '')) : row.req_id
        const subReqParams = isSub ? { parent_sub_id: id } : { requirement_id: id }
        const taskParams = isSub ? { sub_requirement_id: id } : { requirement_id: id }

        const [subReqRes, taskRes] = await Promise.all([
          getSubRequirementList(subReqParams),
          getTaskList(taskParams)
        ])

        const result = { children: [], tasks: [] }
        if (subReqRes.code === 200) {
          result.children = Array.isArray(subReqRes.data) ? subReqRes.data : (subReqRes.data.items || [])
        }
        if (taskRes.code === 200) {
          result.tasks = Array.isArray(taskRes.data) ? taskRes.data : (taskRes.data.items || [])
        }

        // 同步更新列表对应行的进度相关数据（仅父需求）
        if (!isSub) {
          const storeRow = this.findItemInStore(row.req_id)
          if (storeRow) {
            storeRow.tasks = result.tasks
            if (storeRow.children && result.children.length > 0) {
              result.children.forEach(newChild => {
                const targetId = newChild.sub_req_id || newChild.req_id
                const target = storeRow.children.find(c => c.sub_req_id === targetId || c.req_id === `sub_${targetId}`)
                if (target) {
                  target.status = newChild.status
                  target.progress = newChild.progress
                  target.priority = newChild.priority
                }
              })
            }
          }
        }

        return { success: true, ...result }
      } catch (e) {
        console.error('预加载子需求/子任务失败:', e)
        return { success: false, children: [], tasks: [] }
      }
    },

    /**
     * 加载子需求的父需求信息，用于详情抽屉中回显父需求名称
     * @param {object} row - 当前打开详情的子需求行对象
     */
    async loadParentInfo(row) {
      if (!row.is_sub) return
      const parentId = row.parent_id || row.real_parent_id || row.requirement_id
      if (!parentId) return
      this.parentRequirementOptions = []
      try {
        const parent = this.findItemInStore(parentId)
        if (parent) {
          this.parentRequirementOptions = [parent]
          return
        }
        // store 树中找不到，则请求后端
        const res = await getRequirementList({ req_id: parentId, page: 1, page_size: 1 })
        let items = []
        if (res.code === 200) {
          items = res.data.items || (Array.isArray(res.data) ? res.data : [])
        }
        if (items.length > 0) {
          const match = items.find(r => r.req_id == parentId)
          if (match) {
            this.parentRequirementOptions = [match]
            return
          }
        }
        // 列表接口找不到，尝试详情接口
        const detailRes = await getRequirementDetail(parentId)
        if (detailRes.code === 200 && detailRes.data) {
          this.parentRequirementOptions = [detailRes.data]
        }
      } catch (e) {
        console.error('获取父需求信息失败:', e)
      }
    },
  }
})
