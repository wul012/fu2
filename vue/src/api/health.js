import request from '../utils/request'

/**
 * 健康检查 API
 */
export function checkHealth() {
  return request({
    url: '/health/',
    method: 'get'
  })
}

