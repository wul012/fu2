import request from '../utils/request'

/**
 * 3D数据魔方 API
 */

// 获取3D数据魔方数据
export function get3DCubeData(params) {
  // params 可包含 days 和 symbols，后端会返回 dates/symbols/data 三部分。
  return request({
    url: '/cube/3d-data/',
    method: 'get',
    params
  })
}

