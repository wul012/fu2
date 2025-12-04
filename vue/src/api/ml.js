import request from '../utils/request'

/**
 * 机器学习 API
 */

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

