import request from '@/utils/request'

export function getRouters() {
  return request({
    url: '/api/system/menu/getRouters',
    method: 'get'
  })
}

export function getMenuList(params) {
  return request({
    url: '/api/system/menu/list',
    method: 'get',
    params
  })
}

export function getMenu(menuId) {
  return request({
    url: '/api/system/menu/' + menuId,
    method: 'get'
  })
}

export function createMenu(data) {
  return request({
    url: '/api/system/menu/',
    method: 'post',
    data
  })
}

export function updateMenu(data) {
  return request({
    url: '/api/system/menu/',
    method: 'put',
    data
  })
}

export function deleteMenu(menuId) {
  return request({
    url: '/api/system/menu/' + menuId,
    method: 'delete'
  })
}
