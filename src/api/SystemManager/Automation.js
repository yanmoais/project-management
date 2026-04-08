import request from '@/utils/request'

export function getRules(params) {
  return request({
    url: '/api/system/automation/rules',
    method: 'get',
    params
  })
}

export function createRule(data) {
  return request({
    url: '/api/system/automation/rules/create',
    method: 'post',
    data
  })
}

export function updateRule(data) {
  return request({
    url: '/api/system/automation/rules/update',
    method: 'put',
    data
  })
}

export function deleteRule(id) {
  return request({
    url: '/api/system/automation/rules/' + id,
    method: 'delete'
  })
}

export function getLogs(params) {
  return request({
    url: '/api/system/automation/logs',
    method: 'get',
    params
  })
}

export function getEventOptions() {
  return request({
    url: '/api/system/automation/metadata',
    method: 'get'
  })
}

export function toggleRule(data) {
  return request({
    url: '/api/system/automation/rules/update',
    method: 'put',
    data
  })
}
