import request from '@/utils/request'

// 获取所有空间列表
export function getSpaceList() {
  return request({
    url: '/api/project/space/list',
    method: 'get'
  })
}

// 获取我可访问的空间列表（基于部门权限 + 成员表双通道）
export function getMySpaces() {
  return request({
    url: '/api/project/space/my-spaces',
    method: 'get'
  })
}

// 创建空间
export function createSpace(data) {
  return request({
    url: '/api/project/space/create',
    method: 'post',
    data
  })
}

// 更新空间
export function updateSpace(data) {
  return request({
    url: '/api/project/space/update',
    method: 'put',
    data
  })
}

// 删除空间
export function deleteSpace(data) {
  return request({
    url: '/api/project/space/delete',
    method: 'post',
    data
  })
}

// 获取空间成员
export function getSpaceMembers(space_id) {
  return request({
    url: '/api/project/space/members',
    method: 'get',
    params: { space_id }
  })
}

// 添加成员
export function addSpaceMember(data) {
  return request({
    url: '/api/project/space/member/add',
    method: 'post',
    data
  })
}

// 移除成员
export function removeSpaceMember(data) {
  return request({
    url: '/api/project/space/member/remove',
    method: 'post',
    data
  })
}

// 获取空间已配置的部门权限列表
export function getSpaceDeptPermissions(space_id) {
  return request({
    url: '/api/project/space/dept-permissions',
    method: 'get',
    params: { space_id }
  })
}

// 设置空间的部门权限（全量替换）
export function setSpaceDeptPermissions(data) {
  return request({
    url: '/api/project/space/dept-permissions/set',
    method: 'post',
    data
  })
}

// 获取部门树形列表（用于空间部门权限配置）
export function getDeptTreeForSpace() {
  return request({
    url: '/api/project/space/dept-tree',
    method: 'get'
  })
}

// 批量添加部门授权到项目空间
export function addSpaceDept(data) {
  return request({
    url: '/api/project/space/dept/add',
    method: 'post',
    data
  })
}

// 从项目空间移除部门授权（逻辑删除）
export function removeSpaceDept(data) {
  return request({
    url: '/api/project/space/dept/remove',
    method: 'post',
    data
  })
}

