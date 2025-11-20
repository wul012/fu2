import request from '../utils/request'

// 健康检查
export function checkHealth() {
  return request({
    url: '/health/',
    method: 'get'
  })
}

// 数据采集
export function collectData(data) {
  return request({
    url: '/collect/',
    method: 'post',
    data,
    // 采集任务可能耗时较长，单独延长超时时间（默认30s不足以覆盖多符号多年数据）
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
  return request({
    url: '/timeseries/',
    method: 'get',
    params
  })
}

// 计算相关性
export function calculateCorrelation(data) {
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

// ========== 机器学习 API ==========

// 训练模型
export function trainModel(data) {
  return request({
    url: '/ml/train/',
    method: 'post',
    data,
    timeout: 120000  // 2分钟超时
  })
}

// 获取模型列表
export function getModels() {
  return request({
    url: '/ml/models/',
    method: 'get'
  })
}

// 获取模型详情
export function getModelInfo(path) {
  return request({
    url: '/ml/model-info/',
    method: 'get',
    params: { path }
  })
}

// 获取特征重要性
export function getFeatureImportance(path) {
  return request({
    url: '/ml/feature-importance/',
    method: 'get',
    params: { path }
  })
}

// 模型预测
export function predictValue(data) {
  return request({
    url: '/ml/predict/',
    method: 'post',
    data
  })
}

// 删除模型
export function deleteModel(data) {
  return request({
    url: '/ml/delete-model/',
    method: 'post',
    data
  })
}

// 导出 - 时序数据
export function exportTimeseries(data) {
  return request({
    url: '/export/timeseries/',
    method: 'post',
    data
  })
}

// 导出 - 列表
export function listExports(params) {
  return request({
    url: '/export/list/',
    method: 'get',
    params
  })
}

// 导出 - 删除
export function deleteExport(data) {
  return request({
    url: '/export/delete/',
    method: 'post',
    data
  })
}

// 导出 - 生成PDF报告
export function generateReport(data) {
  return request({
    url: '/export/report/',
    method: 'post',
    data,
    timeout: 120000  // 2分钟超时
  })
}

// 3D数据魔方
export function get3DCubeData(params) {
  return request({
    url: '/cube/3d-data/',
    method: 'get',
    params
  })
}
