import request from '../utils/request'

/**
 * 数据导出 API
 */

// 导出时序数据
export function exportTimeseries(data) {
  return request({
    url: '/export/timeseries/',
    method: 'post',
    data
  })
}

// 获取导出列表
export function listExports(params) {
  return request({
    url: '/export/list/',
    method: 'get',
    params
  })
}

// 删除导出文件
export function deleteExport(data) {
  return request({
    url: '/export/delete/',
    method: 'post',
    data
  })
}

// 生成PDF报告
export function generateReport(data) {
  return request({
    url: '/export/report/',
    method: 'post',
    data,
    timeout: 120000  // 2分钟超时
  })
}

