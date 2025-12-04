import request from '../utils/request'

/**
 * 3D数据魔方 API
 */

// 获取3D数据魔方数据
export function get3DCubeData(params) {
  return request({
    url: '/cube/3d-data/',
    method: 'get',
    params
  })
}

