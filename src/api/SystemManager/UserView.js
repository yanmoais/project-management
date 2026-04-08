import request from '@/utils/request'

export function getUserList(params) {
  return request({
    url: '/api/system/user/list',
    method: 'get',
    params
  })
}

export function getUser(userId) {
  return request({
    url: '/api/system/user/' + userId,
    method: 'get'
  })
}

export function createUser(data) {
  return request({
    url: '/api/system/user/',
    method: 'post',
    data
  })
}

export function updateUser(data) {
  return request({
    url: '/api/system/user/',
    method: 'put',
    data
  })
}

export function deleteUser(userId) {
  return request({
    url: '/api/system/user/' + userId,
    method: 'delete'
  })
}
