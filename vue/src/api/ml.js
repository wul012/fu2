import request from '../utils/request'

/**
 * 机器学习 API
 */

// 训练模型
export function trainModel(data) {
  // 传统机器学习训练，后端对应 /api/ml/train/，模型保存为 .joblib。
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
  // data 至少包含 model_path；后端会用模型保存的 metadata 重建特征。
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

