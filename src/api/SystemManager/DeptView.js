import request from '@/utils/request'

export function getDeptList(params) {
  return request({
    url: '/api/system/dept/list',
    method: 'get',
    params
  })
}

export function getDept(deptId) {
  return request({
    url: '/api/system/dept/' + deptId,
    method: 'get'
  })
}

export function createDept(data) {
  return request({
    url: '/api/system/dept/',
    method: 'post',
    data
  })
}

export function updateDept(data) {
  return request({
    url: '/api/system/dept/',
    method: 'put',
    data
  })
}

export function deleteDept(deptId) {
  return request({
    url: '/api/system/dept/' + deptId,
    method: 'delete'
  })
}
