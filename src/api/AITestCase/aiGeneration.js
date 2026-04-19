/**
 * AI 测试用例生成 — API 封装
 * 包含会话管理、测试点操作、用例生成与入库等接口
 */

import request from '@/utils/request'

/**
 * 创建 AI 生成会话
 * 参数：
 *   data.project_id (number): 项目ID
 *   data.context_config (object): 上下文关联配置
 * 返回：
 *   { session_id, session_code, langgraph_thread_id }
 */
export function createAISession(data) {
  return request({
    url: '/api/ai-testcase/session/create',
    method: 'post',
    data
  })
}

/**
 * 获取自定义模型配置列表 (M-02)
 */
export function getCustomModelList() {
  return request({
    url: '/api/ai-testcase/models/custom-list',
    method: 'get'
  })
}

/**
 * 创建自定义模型配置 (M-02)
 */
export function createCustomModel(data) {
  return request({
    url: '/api/ai-testcase/models/custom',
    method: 'post',
    data
  })
}

/**
 * 更新自定义模型配置 (M-02)
 */
export function updateCustomModel(configId, data) {
  return request({
    url: `/api/ai-testcase/models/custom/${configId}`,
    method: 'put',
    data
  })
}

/**
 * 删除自定义模型配置 (M-02)
 */
export function deleteCustomModel(configId) {
  return request({
    url: `/api/ai-testcase/models/custom/${configId}`,
    method: 'delete'
  })
}

/**
 * 获取会话列表
 * 参数：
 *   params.project_id (number): 项目ID
 *   params.page (number): 页码
 *   params.page_size (number): 每页数量
 * 返回：
 *   { items, total, page, page_size }
 */
export function getSessionList(params) {
  return request({
    url: '/api/ai-testcase/session/list',
    method: 'get',
    params
  })
}

/**
 * 获取会话详情
 * 参数：
 *   sessionId (number): 会话ID
 * 返回：
 *   会话详情对象
 */
export function getSessionDetail(sessionId) {
  return request({
    url: `/api/ai-testcase/session/${sessionId}`,
    method: 'get'
  })
}

/**
 * 更新会话标题
 * 参数：
 *   sessionId (number): 会话ID
 *   title (string): 新标题
 */
export function updateSessionTitle(sessionId, title) {
  return request({
    url: `/api/ai-testcase/session/${sessionId}/title`,
    method: 'put',
    data: { title }
  })
}

/**
 * 获取会话历史消息
 * 参数：
 *   sessionId (number): 会话ID
 *   params (object): 分页等查询参数
 * 返回：
 *   { items, total, page, page_size, legacy_fallback_used }
 */
export function getSessionMessages(sessionId, params = {}) {
  return request({
    url: `/api/ai-testcase/session/${sessionId}/messages`,
    method: 'get',
    params
  })
}

/**
 * 获取上下文快照
 * 参数：
 *   sessionId (number): 会话ID
 * 返回：
 *   上下文快照详情
 */
export function getContextSnapshot(sessionId) {
  return request({
    url: `/api/ai-testcase/context/snapshot/${sessionId}`,
    method: 'get'
  })
}

/**
 * 更新会话上下文配置
 * 参数：
 *   data.session_id (number): 会话ID
 *   data.context_config (object): 最新上下文配置
 * 返回：
 *   更新后的会话详情
 */
export function updateAISessionContext(data) {
  return request({
    url: '/api/ai-testcase/session/context',
    method: 'put',
    data,
    timeout: 30000
  })
}

/**
 * 获取测试点列表
 * 参数：
 *   sessionId (number): 会话ID
 * 返回：
 *   测试点数组
 */
export function getTestPoints(sessionId) {
  return request({
    url: `/api/ai-testcase/test-points/${sessionId}`,
    method: 'get'
  })
}

/**
 * 确认测试点
 * 参数：
 *   data.session_id (number): 会话ID
 *   data.confirmed_points (array): 确认后的测试点列表
 * 返回：
 *   确认结果
 */
export function confirmTestPoints(data) {
  return request({
    url: '/api/ai-testcase/test-points/confirm',
    method: 'put',
    data
  })
}

/**
 * 保存用例到数据库
 * 参数：
 *   data.session_id (number): 会话ID
 *   data.cases (array): 用例列表
 *   data.module_id (number): 模块ID
 *   data.plan_id (number): 计划ID
 *   data.req_id (number): 需求ID
 *   data.sub_req_id (number): 子需求ID
 * 返回：
 *   { saved_count, failed_count, case_codes }
 */
export function saveCasesToDB(data) {
  return request({
    url: '/api/ai-testcase/cases/save',
    method: 'post',
    data
  })
}

/**
 * 删除会话
 * 参数：
 *   sessionId (number): 会话ID
 * 返回：
 *   删除结果
 */
export function deleteSession(sessionId) {
  return request({
    url: `/api/ai-testcase/session/${sessionId}`,
    method: 'delete'
  })
}

/**
 * 上传文件附件并解析内容
 * 参数：
 *   files (FileList/Array): 要上传的文件列表
 * 返回：
 *   { data: [{ name, text, source_type }] }
 */
export function uploadAttachment(files) {
  const formData = new FormData()
  for (const file of files) {
    formData.append('files', file)
  }
  return request({
    url: '/api/ai-testcase/attachment/upload',
    method: 'post',
    data: formData,
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 120000
  })
}

/**
 * 解析URL链接内容
 * 参数：
 *   url (string): 要解析的链接地址
 * 返回：
 *   { data: { name, text, url, source_type } }
 */
export function parseUrl(url) {
  return request({
    url: '/api/ai-testcase/attachment/parse-url',
    method: 'post',
    data: { url },
    timeout: 120000
  })
}

/**
 * 导出用例文件（Excel / Xmind）
 * 参数：
 *   data.cases (array): 用例列表
 *   data.format (string): 导出格式 'excel' 或 'xmind'
 *   data.session_code (string): 会话编号
 * 返回：
 *   Blob: 文件二进制数据
 */
export function exportCases(data) {
  return request({
    url: '/api/ai-testcase/export',
    method: 'post',
    data,
    responseType: 'blob',
    timeout: 120000
  })
}

/**
 * 按日期分组获取当前用户的会话列表
 * 参数：
 *   params.project_id (number): 项目ID（可选）
 * 返回：
 *   { today: [], yesterday: [], this_week: [], earlier: [] }
 */
export function getGroupedSessionList(params) {
  return request({
    url: '/api/ai-testcase/session/grouped-list',
    method: 'get',
    params
  })
}

/**
 * 获取可用模型列表
 * 返回：
 *   [{ model_id, model_name, provider, is_default }]
 */
export function getAvailableModels() {
  return request({
    url: '/api/ai-testcase/models/available',
    method: 'get'
  })
}

/**
 * 获取会话 Token 统计和资费信息
 * 参数：
 *   sessionId (number): 会话ID
 * 返回：
 *   { total_tokens, estimated_cost, context_window }
 */
export function getSessionTokenStats(sessionId) {
  return request({
    url: `/api/ai-testcase/session/${sessionId}/token-stats`,
    method: 'get'
  })
}

/**
 * 获取当前用户知识库列表
 * 返回：
 *   知识库文档数组
 */
export function getUserKnowledgeList() {
  return request({
    url: '/api/ai-testcase/knowledge/user-list',
    method: 'get'
  })
}
