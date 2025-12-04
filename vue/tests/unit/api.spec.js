/**
 * API 服务层测试
 */
import { describe, it, expect, vi, beforeEach } from 'vitest'

// 模拟 request 模块
vi.mock('@/utils/request', () => ({
  default: vi.fn()
}))

import request from '@/utils/request'

describe('API Services', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  describe('Health API', () => {
    it('should call health endpoint', async () => {
      request.mockResolvedValueOnce({ ok: true, service: 'finlab-api' })
      
      const { checkHealth } = await import('@/api/health')
      const result = await checkHealth()
      
      expect(request).toHaveBeenCalledWith({
        url: '/health/',
        method: 'get'
      })
      expect(result.ok).toBe(true)
    })
  })

  describe('Data API', () => {
    it('should call collect endpoint with correct params', async () => {
      const mockResponse = { status: 'success', records_processed: 100 }
      request.mockResolvedValueOnce(mockResponse)
      
      const { collectData } = await import('@/api/data')
      const params = {
        source_type: 'yfinance',
        parameters: { symbols: ['USDCNY=X'] }
      }
      
      const result = await collectData(params)
      
      expect(request).toHaveBeenCalledWith({
        url: '/collect/',
        method: 'post',
        data: params,
        timeout: 300000
      })
      expect(result.status).toBe('success')
    })

    it('should call symbols endpoint', async () => {
      const mockSymbols = { symbols: [{ symbol: 'USDCNY=X' }] }
      request.mockResolvedValueOnce(mockSymbols)
      
      const { getSymbols } = await import('@/api/data')
      const result = await getSymbols()
      
      expect(request).toHaveBeenCalledWith({
        url: '/symbols/',
        method: 'get'
      })
      expect(result.symbols).toHaveLength(1)
    })

    it('should call timeseries endpoint with params', async () => {
      const mockData = { symbol: 'USDCNY=X', data: [] }
      request.mockResolvedValueOnce(mockData)
      
      const { getTimeSeries } = await import('@/api/data')
      const params = { symbol: 'USDCNY=X', start_date: '2024-01-01' }
      
      await getTimeSeries(params)
      
      expect(request).toHaveBeenCalledWith({
        url: '/timeseries/',
        method: 'get',
        params
      })
    })
  })

  describe('ML API', () => {
    it('should call train endpoint', async () => {
      request.mockResolvedValueOnce({ success: true, model_id: 1 })
      
      const { trainModel } = await import('@/api/ml')
      const trainData = { algorithm: 'ridge', target: 'USDCNY=X' }
      
      await trainModel(trainData)
      
      expect(request).toHaveBeenCalledWith({
        url: '/ml/train/',
        method: 'post',
        data: trainData,
        timeout: 120000
      })
    })

    it('should call models list endpoint', async () => {
      request.mockResolvedValueOnce({ models: [] })
      
      const { getModels } = await import('@/api/ml')
      await getModels()
      
      expect(request).toHaveBeenCalledWith({
        url: '/ml/models/',
        method: 'get'
      })
    })
  })

  describe('Export API', () => {
    it('should call report generation endpoint', async () => {
      request.mockResolvedValueOnce({ success: true, file_path: '/exports/report.pdf' })
      
      const { generateReport } = await import('@/api/export')
      const reportData = { symbol: 'USDCNY=X', start_date: '2024-01-01' }
      
      await generateReport(reportData)
      
      expect(request).toHaveBeenCalledWith({
        url: '/export/report/',
        method: 'post',
        data: reportData,
        timeout: 120000
      })
    })
  })
})






