import request from '../utils/request'

/**
 * 数据采集与管理 API
 */

// 数据采集
export function collectData(data) {
  // data 结构示例：
  // { source_type: 'yfinance', parameters: { symbols, start_date, end_date } }
  return request({
    url: '/collect/',
    method: 'post',
    data,
    // 采集任务可能耗时较长，单独延长超时时间
    timeout: 300000
  })
}

// 获取可用符号列表
export function getSymbols() {
  return request({
    url: '/symbols/',
    method: 'get'
  })
}

// 获取时序数据
export function getTimeSeries(params) {
  // params 示例：{ symbol: 'USDCNY=X', start_date: '2024-01-01', end_date: '2024-12-31' }
  return request({
    url: '/timeseries/',
    method: 'get',
    params
  })
}

// 计算相关性
export function calculateCorrelation(data) {
  // data 示例：{ symbols: ['USDCNY=X', 'GC=F'], start_date, end_date }
  return request({
    url: '/metrics/correlation/',
    method: 'post',
    data
  })
}

// 清空时序数据（可选按 symbols）
export function clearTimeseriesData(data) {
  return request({
    url: '/data/clear-timeseries/',
    method: 'post',
    data
  })
}

// 清空采集记录（可选按 ids）
export function clearEtlRuns(data) {
  return request({
    url: '/data/clear-etl-runs/',
    method: 'post',
    data
  })
}

// 获取ETL任务列表
export function getETLRuns(params) {
  return request({
    url: '/etl-runs/',
    method: 'get',
    params
  })
}

// 获取数据源列表
export function getDataSources() {
  return request({
    url: '/sources/',
    method: 'get'
  })
}

// 获取指标列表
export function getIndicators(params) {
  return request({
    url: '/indicators/',
    method: 'get',
    params
  })
}

// 获取时间序列列表
export function getSeriesList(params) {
  return request({
    url: '/series/',
    method: 'get',
    params
  })
}

// 获取特定序列的数据点
export function getSeriesData(id, params) {
  return request({
    url: `/series/${id}/data/`,
    method: 'get',
    params
  })
}

