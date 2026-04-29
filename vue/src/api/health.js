import request from '../utils/request'

/**
 * 健康检查 API
 */
export function checkHealth() {
  // 简单探活接口，用于确认后端 Django 服务是否正在运行。
  return request({
    url: '/health/',
    method: 'get'
  })
}

