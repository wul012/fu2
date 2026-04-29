/**
 * API 服务统一入口
 * 所有 API 函数从子模块导出，保持向后兼容
 *
 * 页面组件建议统一从 '../api' 引入，而不是直接引入具体文件。
 * 这样以后调整目录结构时，页面代码改动更少。
 */

// 健康检查
export { checkHealth } from './health'

// 数据采集与管理
export {
  collectData,
  getSymbols,
  getTimeSeries,
  calculateCorrelation,
  clearTimeseriesData,
  clearEtlRuns,
  getETLRuns,
  getDataSources,
  getIndicators,
  getSeriesList,
  getSeriesData
} from './data'

// 机器学习
export {
  trainModel,
  getModels,
  getModelInfo,
  getFeatureImportance,
  predictValue,
  deleteModel
} from './ml'

// 数据导出
export {
  exportTimeseries,
  listExports,
  deleteExport,
  generateReport
} from './export'

// 3D数据魔方
export { get3DCubeData } from './cube'
