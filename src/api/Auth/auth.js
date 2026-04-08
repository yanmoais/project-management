import request from '@/utils/request'

// 登录
export function login(data) {
  return request({
    url: '/api/login',
    method: 'post',
    data
  })
}

// 注册
export function register(data) {
  return request({
    url: '/api/register',
    method: 'post',
    data
  })
}

// 获取用户信息
export function getInfo() {
  return request({
    url: '/api/user/info',
    method: 'get'
  })
}

// 登出
export function logout() {
  return request({
    url: '/api/logout',
    method: 'post'
  })
}

// 刷新当前用户权限缓存（清除 Redis 旧缓存并重新从数据库加载）
export function refreshPermissions() {
  return request({
    url: '/api/user/refresh-permissions',
    method: 'post'
  })
}

