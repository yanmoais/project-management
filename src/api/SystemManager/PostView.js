import request from '@/utils/request'

export function getPostList(params) {
  return request({
    url: '/api/system/post/list',
    method: 'get',
    params
  })
}

export function getPost(postId) {
  return request({
    url: '/api/system/post/' + postId,
    method: 'get'
  })
}

export function createPost(data) {
  return request({
    url: '/api/system/post/',
    method: 'post',
    data
  })
}

export function updatePost(data) {
  return request({
    url: '/api/system/post/',
    method: 'put',
    data
  })
}

export function deletePost(postId) {
  return request({
    url: '/api/system/post/' + postId,
    method: 'delete'
  })
}
