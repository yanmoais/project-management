import request from '@/utils/request'

export function getRoleList(params) {
  return request({
    url: '/api/system/role/list',
    method: 'get',
    params
  })
}

export function getRole(roleId) {
  return request({
    url: '/api/system/role/' + roleId,
    method: 'get'
  })
}

export function createRole(data) {
  return request({
    url: '/api/system/role/',
    method: 'post',
    data
  })
}

export function updateRole(data) {
  return request({
    url: '/api/system/role/',
    method: 'put',
    data
  })
}

export function deleteRole(roleId) {
  return request({
    url: '/api/system/role/' + roleId,
    method: 'delete'
  })
}
