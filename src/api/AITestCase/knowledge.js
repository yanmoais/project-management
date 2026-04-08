/**
 * AI 知识库管理 — API 封装
 * 包含知识库文档的上传、列表查询、删除、同步等接口
 */

import request from '@/utils/request'

/**
 * 获取知识库文档树形结构（按文档类型和项目分组）
 * 用于上下文配置面板的层级多选
 * 返回：
 *   按 doc_type 分组的树形结构数据
 */
export function getKnowledgeTree() {
  return request({
    url: '/api/ai-testcase/knowledge/tree',
    method: 'get'
  })
}

/**
 * 获取知识库文档列表
 * 参数：
 *   params.project_id (number): 项目ID
 *   params.doc_type (string): 文档类型（可选）
 *   params.page (number): 页码
 *   params.page_size (number): 每页数量
 * 返回：
 *   { items, total, page, page_size }
 */
export function getKnowledgeDocs(params) {
  return request({
    url: '/api/ai-testcase/knowledge/list',
    method: 'get',
    params
  })
}

/**
 * 删除知识库文档
 * 参数：
 *   docId (number): 文档ID
 * 返回：
 *   删除结果
 */
export function deleteKnowledgeDoc(docId) {
  return request({
    url: `/api/ai-testcase/knowledge/${docId}`,
    method: 'delete'
  })
}

/**
 * 手动触发知识库同步
 * 参数：
 *   data.project_id (number): 项目ID
 *   data.doc_type (string): 文档类型（可选）
 * 返回：
 *   同步结果统计
 */
export function syncKnowledge(params) {
  return request({
    url: '/api/ai-testcase/knowledge/sync',
    method: 'post',
    params
  })
}
