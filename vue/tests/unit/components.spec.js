/**
 * Vue Components Unit Tests
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'

// Mock the entire API module
vi.mock('@/api', () => ({
  checkHealth: vi.fn(),
  getSymbols: vi.fn(),
  getETLRuns: vi.fn()
}))

import { checkHealth, getSymbols, getETLRuns } from '@/api'
import Dashboard from '@/views/Dashboard.vue'

describe('Dashboard Component', () => {
  
  beforeEach(() => {
    // Reset mocks before each test
    vi.resetAllMocks()

    // Provide default successful mock implementations
    checkHealth.mockResolvedValue({ ok: true, service: 'finlab-api', message: 'healthy' })
    getSymbols.mockResolvedValue({ 
      symbols: [
        { symbol: 'USDCNY=X', data_count: 100 }, 
        { symbol: 'XAUUSD=X', data_count: 200 }
      ] 
    })
    getETLRuns.mockResolvedValue({ 
      results: [
        { id: 1, task_type: 'collect', status: 'success', created_at: '2024-01-01T00:00:00Z' }
      ], 
      count: 1 
    })
  })

  it('should render without crashing', () => {
    const wrapper = mount(Dashboard, {
      global: {
        stubs: ['el-icon', 'el-card', 'el-row', 'el-col', 'el-table', 'el-table-column', 'el-tag', 'el-button', 'router-link']
      }
    })
    expect(wrapper.exists()).toBe(true)
  })

  it('should call API on mount', async () => {
    mount(Dashboard, {
      global: {
        stubs: ['el-icon', 'el-card', 'el-row', 'el-col', 'el-table', 'el-table-column', 'el-tag', 'el-button', 'router-link']
      }
    })
    
    await flushPromises()
    
    expect(checkHealth).toHaveBeenCalled()
    expect(getSymbols).toHaveBeenCalled()
    expect(getETLRuns).toHaveBeenCalled()
  })

  it('should calculate statistics correctly after API response', async () => {
    const wrapper = mount(Dashboard, {
      global: {
        stubs: ['el-icon', 'el-card', 'el-row', 'el-col', 'el-table', 'el-table-column', 'el-tag', 'el-button', 'router-link']
      }
    })
    
    await flushPromises()
    
    // Access the component's internal state via vm
    // totalSymbols should be 2, totalRecords should be 300 (100 + 200)
    expect(wrapper.vm.stats.totalSymbols).toBe(2)
    expect(wrapper.vm.stats.totalRecords).toBe(300)
    expect(wrapper.vm.stats.successTasks).toBe(1)
    expect(wrapper.vm.stats.failedTasks).toBe(0)
  })

  it('should handle API errors gracefully', async () => {
    // Override default mock to simulate an error
    checkHealth.mockRejectedValue(new Error('API is down'))
    getSymbols.mockRejectedValue(new Error('API is down'))
    getETLRuns.mockRejectedValue(new Error('API is down'))

    const wrapper = mount(Dashboard, {
      global: {
        stubs: ['el-icon', 'el-card', 'el-row', 'el-col', 'el-table', 'el-table-column', 'el-tag', 'el-button', 'router-link']
      }
    })
    
    await flushPromises()
    
    // Component should still render without crashing
    expect(wrapper.exists()).toBe(true)
    // Loading should be false after error
    expect(wrapper.vm.loading).toBe(false)
  })

  it('should store symbols data correctly', async () => {
    const wrapper = mount(Dashboard, {
      global: {
        stubs: ['el-icon', 'el-card', 'el-row', 'el-col', 'el-table', 'el-table-column', 'el-tag', 'el-button', 'router-link']
      }
    })
    
    await flushPromises()
    
    // Verify symbols data is stored
    expect(wrapper.vm.symbols.length).toBe(2)
    expect(wrapper.vm.symbols[0].symbol).toBe('USDCNY=X')
    expect(wrapper.vm.symbols[1].symbol).toBe('XAUUSD=X')
  })
})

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






