/**
 * Vue 组件测试
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, shallowMount } from '@vue/test-utils'
import { nextTick } from 'vue'

// 模拟 API 模块
vi.mock('@/api', () => ({
  checkHealth: vi.fn(),
  getSymbols: vi.fn(),
  getETLRuns: vi.fn()
}))

import { checkHealth, getSymbols, getETLRuns } from '@/api'

describe('Dashboard Component', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    
    // 设置默认模拟返回值
    checkHealth.mockResolvedValue({ ok: true, service: 'finlab-api', message: 'healthy' })
    getSymbols.mockResolvedValue({ symbols: [] })
    getETLRuns.mockResolvedValue({ results: [] })
  })

  it('should render loading state initially', async () => {
    const Dashboard = (await import('@/views/Dashboard.vue')).default
    
    const wrapper = shallowMount(Dashboard, {
      global: {
        stubs: {
          'el-row': true,
          'el-col': true,
          'el-card': true,
          'el-table': true,
          'el-table-column': true,
          'el-tag': true,
          'el-button': true,
          'el-empty': true,
          'el-descriptions': true,
          'el-descriptions-item': true,
          'el-icon': true,
          'router-link': true
        },
        directives: {
          loading: () => {}
        }
      }
    })
    
    expect(wrapper.exists()).toBe(true)
  })

  it('should call API on mount', async () => {
    const Dashboard = (await import('@/views/Dashboard.vue')).default
    
    shallowMount(Dashboard, {
      global: {
        stubs: {
          'el-row': true,
          'el-col': true,
          'el-card': true,
          'el-table': true,
          'el-table-column': true,
          'el-tag': true,
          'el-button': true,
          'el-empty': true,
          'el-descriptions': true,
          'el-descriptions-item': true,
          'el-icon': true,
          'router-link': true
        },
        directives: {
          loading: () => {}
        }
      }
    })
    
    await nextTick()
    
    expect(checkHealth).toHaveBeenCalled()
    expect(getSymbols).toHaveBeenCalled()
    expect(getETLRuns).toHaveBeenCalled()
  })
})

describe('Utility Functions', () => {
  it('should format date correctly', () => {
    const formatDate = (dateString) => {
      return new Date(dateString).toLocaleString('zh-CN')
    }
    
    const result = formatDate('2024-01-15T10:30:00Z')
    expect(result).toContain('2024')
  })

  it('should map status to correct type', () => {
    const getStatusType = (status) => {
      const types = {
        'success': 'success',
        'failed': 'danger',
        'running': 'warning',
        'pending': 'info'
      }
      return types[status] || 'info'
    }
    
    expect(getStatusType('success')).toBe('success')
    expect(getStatusType('failed')).toBe('danger')
    expect(getStatusType('running')).toBe('warning')
    expect(getStatusType('unknown')).toBe('info')
  })
})

describe('Router Configuration', () => {
  it('should have all required routes', async () => {
    const router = (await import('@/router')).default
    
    const routes = router.options.routes
    const routeNames = routes.map(r => r.path)
    
    expect(routeNames).toContain('/')
    expect(routes.length).toBeGreaterThan(0)
  })
})




