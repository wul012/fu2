import request from '../utils/request'

/**
 * 数据导出 API
 */

// 导出时序数据
export function exportTimeseries(data) {
  // data 示例：{ symbol, start_date, end_date, format: 'csv'|'xlsx'|'json' }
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
  // PDF 生成相对耗时，因此单独设置更长的 timeout。
  return request({
    url: '/export/report/',
    method: 'post',
    data,
    timeout: 120000  // 2分钟超时
  })
}

