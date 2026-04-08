import request from '@/utils/request'

export function getNoticeList(params) {
  return request({
    url: '/api/system/notice/list',
    method: 'get',
    params
  })
}

export function getNotice(noticeId) {
  return request({
    url: '/api/system/notice/' + noticeId,
    method: 'get'
  })
}

export function createNotice(data) {
  return request({
    url: '/api/system/notice/',
    method: 'post',
    data
  })
}

export function updateNotice(data) {
  return request({
    url: '/api/system/notice/',
    method: 'put',
    data
  })
}

export function deleteNotice(noticeId) {
  return request({
    url: '/api/system/notice/' + noticeId,
    method: 'delete'
  })
}
