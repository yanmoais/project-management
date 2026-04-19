import { defineStore } from 'pinia'
import {
  createAISession,
  getSessionList,
  getSessionDetail,
  getSessionMessages,
  updateAISessionContext,
  getTestPoints,
  confirmTestPoints,
  saveCasesToDB,
  deleteSession,
  getContextSnapshot,
  getGroupedSessionList,
  getAvailableModels,
  getSessionTokenStats,
  getUserKnowledgeList
} from '@/api/AITestCase/aiGeneration'

/**
 * 归一化上下文配置
 * 功能描述：补齐上下文字段，保证附件结构完整
 * 参数：
 *   contextConfig (Object): 原始上下文配置
 * 返回：
 *   Object: 归一化后的上下文配置
 */
function normalizeContextConfig(contextConfig) {
  const config = contextConfig || {}
  const attachments = (config.attachments || []).map(item => ({
    attachment_id: item.attachment_id,
    name: item.name || '',
    text: item.text || '',
    source_type: item.source_type || 'file',
    url: item.url || null,
    is_primary: !!item.is_primary
  }))

  if (attachments.length > 0 && !attachments.some(item => item.is_primary)) {
    attachments[0].is_primary = true
  }

  let primaryLocked = false
  attachments.forEach(item => {
    if (item.is_primary && !primaryLocked) {
      primaryLocked = true
      return
    }
    if (item.is_primary && primaryLocked) {
      item.is_primary = false
    }
  })

  return {
    project_id: config.project_id || null,
    req_ids: [...(config.req_ids || [])],
    sub_req_ids: [...(config.sub_req_ids || [])],
    defect_ids: [...(config.defect_ids || [])],
    case_ids: [...(config.case_ids || [])],
    doc_ids: [...(config.doc_ids || [])],
    knowledge_doc_ids: { ...(config.knowledge_doc_ids || {}) },
    attachment_context: config.attachment_context || '',
    attachments
  }
}

const AI_LAST_SESSION_STORAGE_KEY = 'ai_testcase_last_session'

/**
 * 获取当前登录用户标识
 * 返回：
 *   string: 当前登录用户名
 */
function getCurrentAIUserKey() {
  try {
    const rawUser = localStorage.getItem('user')
    if (!rawUser) return ''
    const parsedUser = JSON.parse(rawUser)
    return parsedUser?.username || parsedUser?.name || ''
  } catch {
    return ''
  }
}

/**
 * 持久化最近一次选中的会话
 * 参数：
 *   sessionId (number): 会话ID
 */
function persistLastSessionId(sessionId) {
  if (!sessionId) return
  const userKey = getCurrentAIUserKey()
  if (!userKey) return
  localStorage.setItem(AI_LAST_SESSION_STORAGE_KEY, JSON.stringify({
    user_key: userKey,
    session_id: sessionId
  }))
}

/**
 * 读取最近一次选中的会话
 * 返回：
 *   number | null: 最近会话ID
 */
function getPersistedLastSessionId() {
  try {
    const rawValue = localStorage.getItem(AI_LAST_SESSION_STORAGE_KEY)
    if (!rawValue) return null
    const parsedValue = JSON.parse(rawValue)
    if (!parsedValue?.session_id) return null
    if (parsedValue.user_key !== getCurrentAIUserKey()) return null
    return Number(parsedValue.session_id) || null
  } catch {
    return null
  }
}

/**
 * 清理最近一次选中的会话缓存
 * 参数：
 *   sessionId (number | null): 需要清理的会话ID，不传则直接清空
 */
function clearPersistedLastSessionId(sessionId = null) {
  if (!sessionId) {
    localStorage.removeItem(AI_LAST_SESSION_STORAGE_KEY)
    return
  }
  const persistedSessionId = getPersistedLastSessionId()
  if (persistedSessionId === Number(sessionId)) {
    localStorage.removeItem(AI_LAST_SESSION_STORAGE_KEY)
  }
}

/**
 * AI 测试用例生成状态管理
 * 功能描述：管理 AI 用例生成平台的全局状态，包括会话、测试点、用例、对话消息等
 */
export const useAITestCaseStore = defineStore('aiTestCase', {
  state: () => ({
    /** 当前会话ID */
    currentSessionId: null,
    /** 当前会话对象 */
    currentSession: null,
    /** LangGraph Thread ID */
    langgraphThreadId: null,
    /** 会话上下文快照 */
    contextSnapshot: null,
    /** 会话列表 */
    sessionList: [],
    /** 当前阶段：init | extracting | reviewing | generating | completed */
    currentPhase: 'init',
    /** 提取的测试点列表 */
    testPoints: [],
    /** 生成的用例列表 */
    generatedCases: [],
    /** 上下文配置 */
    contextConfig: {
      project_id: null,
      req_ids: [],
      sub_req_ids: [],
      defect_ids: [],
      case_ids: [],
      doc_ids: [],
      knowledge_doc_ids: {},
      attachment_context: '',
      attachments: []
    },
    /** 对话消息列表 */
    messages: [],
    /** 是否正在流式输出 */
    isStreaming: false,
    /** 加载状态 */
    loading: false,
    /** 按日期分组的会话列表 */
    groupedSessionList: {
      today: [],
      yesterday: [],
      this_week: [],
      earlier: []
    },
    /** 可用模型列表 */
    availableModels: [],
    /** 当前选中的模型ID */
    selectedModelId: '',
    /** Token 统计数据 */
    tokenStats: null,
    /** 用户知识库列表 */
    userKnowledgeList: [],
    /** 当前选中的知识库文档ID列表 */
    selectedKnowledgeIds: []
  }),

  getters: {
    /**
     * 上下文已配置项数量
     * 返回：number
     */
    contextCount(state) {
      const c = state.contextConfig
      /** 计算知识库已选文档总数 */
      const knowledgeCount = c.knowledge_doc_ids
        ? Object.values(c.knowledge_doc_ids).reduce((sum, ids) => sum + (Array.isArray(ids) ? ids.length : 0), 0)
        : 0
      return (c.req_ids?.length || 0)
        + (c.sub_req_ids?.length || 0)
        + (c.defect_ids?.length || 0)
        + (c.case_ids?.length || 0)
        + (c.doc_ids?.length || 0)
        + knowledgeCount
        + (c.attachments?.length || 0)
    },

    /**
     * 当前阶段步骤索引（el-steps 使用）
     * 返回：number
     */
    currentStepIndex(state) {
      const map = { init: 0, extracting: 1, reviewing: 2, generating: 3, completed: 4 }
      return map[state.currentPhase] || 0
    },

    /**
     * 是否有已生成的用例
     * 返回：boolean
     */
    hasGeneratedCases(state) {
      return state.generatedCases.length > 0
    }
  },

  actions: {
    /**
     * 重置会话状态
     */
    resetSession() {
      this.currentSessionId = null
      this.currentSession = null
      this.langgraphThreadId = null
      this.contextSnapshot = null
      this.currentPhase = 'init'
      this.testPoints = []
      this.generatedCases = []
      this.contextConfig = normalizeContextConfig({})
      this.messages = []
      this.isStreaming = false
      clearPersistedLastSessionId()
    },

    /**
     * 获取持久化的最近会话ID
     * 返回：
     *   number | null: 最近会话ID
     */
    getLastSessionId() {
      return getPersistedLastSessionId()
    },

    /**
     * 清理持久化的最近会话ID
     * 参数：
     *   sessionId (number | null): 会话ID，可选
     */
    clearLastSessionId(sessionId = null) {
      clearPersistedLastSessionId(sessionId)
    },

    /**
     * 设置当前阶段
     * 参数：
     *   phase (string): 阶段标识
     */
    setPhase(phase) {
      this.currentPhase = phase
    },

    /**
     * 设置 LangGraph Thread ID
     * 参数：
     *   threadId (string): 线程ID
     */
    setLanggraphThreadId(threadId) {
      this.langgraphThreadId = threadId
    },

    /**
     * 更新测试点列表
     * 参数：
     *   points (Array): 测试点数组
     */
    setTestPoints(points) {
      this.testPoints = points
    },

    /**
     * 更新生成用例列表
     * 参数：
     *   cases (Array): 用例数组
     */
    setGeneratedCases(cases) {
      this.generatedCases = cases
    },

    /**
     * 创建新会话
     * 参数：
     *   data (Object): 包含 project_id 和 context_config
     * 返回：会话信息
     */
    async createSession(data) {
      this.loading = true
      try {
        const res = await createAISession(data)
        if (res.code === 200) {
          this.currentSessionId = res.data.session_id
          persistLastSessionId(res.data.session_id)
          this.langgraphThreadId = res.data.langgraph_thread_id || null
          this.currentSession = {
            ...res.data,
            context_config: normalizeContextConfig(res.data.context_config || data.context_config || {})
          }
          this.currentPhase = res.data.current_phase || 'init'
          this.contextConfig = normalizeContextConfig(res.data.context_config || data.context_config || {})
          this.messages = []
          this.testPoints = []
          this.generatedCases = []
          /* 刷新会话列表 */
          await this.fetchSessionList({ project_id: data.project_id })
        }
        return res
      } finally {
        this.loading = false
      }
    },

    /**
     * 获取会话列表
     * 参数：
     *   params (Object): 查询参数，包含 project_id、page、page_size
     * 返回：会话列表
     */
    async fetchSessionList(params) {
      try {
        /* 过滤掉空值参数，防止传递 null 导致后端验证失败 */
        const cleanParams = {}
        if (params.project_id) cleanParams.project_id = params.project_id
        if (params.page) cleanParams.page = params.page
        if (params.page_size) cleanParams.page_size = params.page_size
        const res = await getSessionList(cleanParams)
        if (res.code === 200) {
          this.sessionList = res.data?.items || res.data || []
        }
        return res
      } catch (error) {
        console.error('获取会话列表失败:', error)
        return Promise.reject(error)
      }
    },

    /**
     * 获取会话详情
     * 参数：
     *   sessionId (number): 会话ID
     * 返回：会话详情对象
     */
    async fetchSessionDetail(sessionId) {
      this.loading = true
      try {
        const res = await getSessionDetail(sessionId)
        if (res.code === 200) {
          this.currentSessionId = sessionId
          persistLastSessionId(sessionId)
          this.langgraphThreadId = res.data.langgraph_thread_id || null
          this.currentSession = {
            ...res.data,
            context_config: normalizeContextConfig(res.data.context_config || {})
          }
          this.contextConfig = normalizeContextConfig(res.data.context_config || {})
          /* 根据会话状态或 current_phase 恢复阶段 */
          const statusPhaseMap = {
            'init': 'init',
            'extracting': 'extracting',
            'reviewing': 'reviewing',
            'confirmed': 'confirmed',
            'generating': 'generating',
            'completed': 'completed'
          }
          this.currentPhase = res.data.current_phase || statusPhaseMap[res.data.status] || 'init'

          /* 恢复测试点和用例数据 */
          this.testPoints = res.data.test_points_json || []
          this.generatedCases = res.data.generated_cases_json || []
        }
        return res
      } finally {
        this.loading = false
      }
    },

    /**
     * 获取会话历史消息
     * 参数：
     *   sessionId (number): 会话ID
     *   params (Object): 分页等查询参数
     * 返回：消息列表
     */
    async fetchSessionMessages(sessionId, params = {}) {
      try {
        const res = await getSessionMessages(sessionId, params)
        if (res.code === 200) {
          return res.data
        }
        return null
      } catch (error) {
        console.error('获取历史消息失败:', error)
        return null
      }
    },

    /**
     * 更新当前会话上下文配置
     * 参数：
     *   sessionId (number): 会话ID
     *   contextConfig (Object): 最新上下文配置
     * 返回：
     *   更新结果
     */
    async updateSessionContext(sessionId, contextConfig) {
      if (!sessionId) {
        this.contextConfig = normalizeContextConfig(contextConfig)
        return { code: 200, data: null }
      }

      const normalizedContext = normalizeContextConfig(contextConfig)
      const currentContext = normalizeContextConfig(this.currentSession?.context_config || this.contextConfig)
      if (JSON.stringify(normalizedContext) === JSON.stringify(currentContext)) {
        this.contextConfig = normalizedContext
        return { code: 200, data: this.currentSession }
      }

      this.loading = true
      try {
        const res = await updateAISessionContext({
          session_id: sessionId,
          context_config: normalizedContext
        })
        if (res.code === 200) {
          this.currentSession = {
            ...res.data,
            context_config: normalizeContextConfig(res.data.context_config || normalizedContext)
          }
          this.contextConfig = normalizeContextConfig(res.data.context_config || normalizedContext)
        }
        return res
      } finally {
        this.loading = false
      }
    },

    /**
     * 获取会话的测试点
     * 参数：
     *   sessionId (number): 会话ID
     * 返回：测试点列表
     */
    async fetchTestPoints(sessionId) {
      try {
        const res = await getTestPoints(sessionId)
        if (res.code === 200) {
          this.testPoints = res.data || []
        }
        return res
      } catch (error) {
        console.error('获取测试点失败:', error)
        return Promise.reject(error)
      }
    },

    /**
     * 确认测试点
     * 参数：
     *   sessionId (number): 会话ID
     *   confirmedPoints (Array): 已确认的完整测试点对象列表
     * 返回：确认结果
     */
    async confirmPoints(sessionId, confirmedPoints) {
      this.loading = true
      try {
        const res = await confirmTestPoints({
          session_id: sessionId,
          confirmed_points: confirmedPoints
        })
        if (res.code === 200) {
          this.currentPhase = 'generating'
        }
        return res
      } finally {
        this.loading = false
      }
    },

    /**
     * 保存用例到数据库
     * 参数：
     *   data (Object): 包含 session_id、project_id、module_id、cases 等
     * 返回：保存结果
     */
    async saveCases(data) {
      this.loading = true
      try {
        const res = await saveCasesToDB(data)
        return res
      } finally {
        this.loading = false
      }
    },

    /**
     * 删除会话
     * 参数：
     *   sessionId (number): 会话ID
     * 返回：删除结果
     */
    async removeSession(sessionId) {
      try {
        const res = await deleteSession(sessionId)
        if (res.code === 200) {
          clearPersistedLastSessionId(sessionId)
          /* 如果删除的是当前会话，重置状态 */
          if (this.currentSessionId === sessionId) {
            this.resetSession()
          }
          /* 从列表中移除 */
          this.sessionList = this.sessionList.filter(s => s.session_id !== sessionId)
        }
        return res
      } catch (error) {
        console.error('删除会话失败:', error)
        return Promise.reject(error)
      }
    },

    /**
     * 获取上下文快照
     * 参数：
     *   sessionId (number): 会话ID
     * 返回：快照结果
     */
    async fetchContextSnapshot(sessionId) {
      try {
        const res = await getContextSnapshot(sessionId)
        if (res.code === 200) {
          this.contextSnapshot = res.data
        }
        return res
      } catch (error) {
        console.error('获取上下文快照失败:', error)
        return Promise.reject(error)
      }
    },

    /**
     * 获取按日期分组的会话列表
     * 参数：
     *   params (Object): 查询参数
     * 返回：分组数据
     */
    async fetchGroupedSessionList(params = {}) {
      try {
        const cleanParams = {}
        if (params.project_id) cleanParams.project_id = params.project_id
        const res = await getGroupedSessionList(cleanParams)
        if (res.code === 200) {
          this.groupedSessionList = res.data || {
            today: [],
            yesterday: [],
            this_week: [],
            earlier: []
          }
          /* 同步扁平列表用于兼容 */
          this.sessionList = [
            ...(res.data?.today || []),
            ...(res.data?.yesterday || []),
            ...(res.data?.this_week || []),
            ...(res.data?.earlier || [])
          ]
        }
        return res
      } catch (error) {
        console.error('获取分组会话列表失败:', error)
        return Promise.reject(error)
      }
    },

    /**
     * 获取可用模型列表
     * 返回：模型列表
     */
    async fetchAvailableModels() {
      try {
        const res = await getAvailableModels()
        if (res.code === 200) {
          this.availableModels = res.data || []
          /* 默认选中 is_default 的模型 */
          const defaultModel = (res.data || []).find(m => m.is_default)
          if (defaultModel && !this.selectedModelId) {
            this.selectedModelId = defaultModel.model_id
          }
        }
        return res
      } catch (error) {
        console.error('获取可用模型列表失败:', error)
        return Promise.reject(error)
      }
    },

    /**
     * 获取会话 Token 统计
     * 参数：
     *   sessionId (number): 会话ID
     * 返回：Token 统计数据
     */
    async fetchTokenStats(sessionId) {
      if (!sessionId) return
      try {
        const res = await getSessionTokenStats(sessionId)
        if (res.code === 200) {
          this.tokenStats = res.data
        }
        return res
      } catch (error) {
        console.error('获取Token统计失败:', error)
        return Promise.reject(error)
      }
    },

    /**
     * 获取用户知识库列表
     * 返回：知识库列表
     */
    async fetchUserKnowledgeList() {
      try {
        const res = await getUserKnowledgeList()
        if (res.code === 200) {
          this.userKnowledgeList = res.data || []
        }
        return res
      } catch (error) {
        console.error('获取用户知识库列表失败:', error)
        return Promise.reject(error)
      }
    },

    /**
     * 设置选中的模型
     * 参数：
     *   modelId (string): 模型ID
     */
    setSelectedModel(modelId) {
      this.selectedModelId = modelId
    },

    /**
     * 设置选中的知识库ID列表
     * 参数：
     *   ids (Array): 知识库文档ID列表
     */
    setSelectedKnowledgeIds(ids) {
      this.selectedKnowledgeIds = ids || []
    }
  }
})
