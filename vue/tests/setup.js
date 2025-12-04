/**
 * Vitest 测试环境配置
 */
import { config } from '@vue/test-utils'
import { vi } from 'vitest'

// 模拟 Element Plus
config.global.stubs = {
  'el-button': true,
  'el-input': true,
  'el-select': true,
  'el-option': true,
  'el-form': true,
  'el-form-item': true,
  'el-table': true,
  'el-table-column': true,
  'el-card': true,
  'el-row': true,
  'el-col': true,
  'el-tag': true,
  'el-icon': true,
  'el-message': true,
  'el-loading': true,
  'el-empty': true,
  'el-descriptions': true,
  'el-descriptions-item': true
}

// 模拟 ECharts
vi.mock('echarts', () => ({
  init: vi.fn(() => ({
    setOption: vi.fn(),
    resize: vi.fn(),
    dispose: vi.fn(),
    on: vi.fn(),
    off: vi.fn()
  })),
  use: vi.fn()
}))

// 模拟 Three.js
vi.mock('three', () => ({
  Scene: vi.fn(),
  PerspectiveCamera: vi.fn(),
  WebGLRenderer: vi.fn(() => ({
    setSize: vi.fn(),
    setPixelRatio: vi.fn(),
    render: vi.fn(),
    dispose: vi.fn(),
    domElement: document.createElement('canvas')
  })),
  Vector3: vi.fn(),
  Color: vi.fn()
}))

// 模拟 axios
vi.mock('axios', () => ({
  default: {
    create: vi.fn(() => ({
      get: vi.fn(),
      post: vi.fn(),
      put: vi.fn(),
      delete: vi.fn(),
      interceptors: {
        request: { use: vi.fn() },
        response: { use: vi.fn() }
      }
    })),
    get: vi.fn(),
    post: vi.fn()
  }
}))

// 全局 console 静默（可选）
// vi.spyOn(console, 'warn').mockImplementation(() => {})
// vi.spyOn(console, 'error').mockImplementation(() => {})






