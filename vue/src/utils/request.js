import axios from 'axios'
import { ElMessage } from 'element-plus'

// 创建axios实例
const service = axios.create({
  // 开发环境下，/api 会被 vite.config.js 代理到 http://127.0.0.1:8000/api。
  baseURL: '/api', // 使用相对路径，通过 Vite 代理转发
  timeout: 30000, // 请求超时时间
  headers: {
    'Content-Type': 'application/json'
  }
})

// 请求拦截器
service.interceptors.request.use(
  config => {
    // 可以在这里添加token等认证信息
    // 如果以后接入登录系统，就在这里把 JWT 放进 Authorization 头。
    // const token = localStorage.getItem('token')
    // if (token) {
    //   config.headers['Authorization'] = `Bearer ${token}`
    // }
    return config
  },
  error => {
    console.error('请求错误:', error)
    return Promise.reject(error)
  }
)

// 响应拦截器
service.interceptors.response.use(
  response => {
    // 后端返回 JSON 时，前端页面通常只关心 response.data。
    const res = response.data
    return res
  },
  error => {
    console.error('响应错误:', error)
    
    let message = '请求失败'
    // error.response 表示服务器返回了 HTTP 错误码；
    // error.request 表示请求发出去了但没有收到响应，常见原因是后端没启动。
    if (error.response) {
      switch (error.response.status) {
        case 400:
          message = '请求参数错误'
          break
        case 401:
          message = '未授权，请登录'
          break
        case 404:
          message = '请求的资源不存在'
          break
        case 500:
          message = '服务器错误'
          break
        default:
          message = error.response.data.message || error.response.data.error || '请求失败'
      }
    } else if (error.request) {
      message = '网络错误，请检查服务器是否启动'
    }
    
    ElMessage.error(message)
    return Promise.reject(error)
  }
)

export default service
