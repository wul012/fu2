<script setup>
import { ref, reactive, onMounted, computed } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getSymbols, exportTimeseries, listExports, deleteExport, generateReport } from '../api'

const exportForm = reactive({
  format: 'csv',
  dataType: 'timeseries',
  symbol: '',
  startDate: '',
  endDate: '',
  includeMetadata: true,
  includeCharts: true,
  includeStatistics: true
})

// 导出格式决定调用哪个后端接口：PDF 走报告生成，其他格式走时序导出。
const exportFormats = [
  { value: 'csv', label: 'CSV 文件', icon: 'Document', description: 'Excel 兼容格式', color: '#409EFF' },
  { value: 'xlsx', label: 'Excel 文件', icon: 'DocumentCopy', description: 'Excel 工作簿', color: '#67C23A' },
  { value: 'json', label: 'JSON 文件', icon: 'Tickets', description: '结构化数据', color: '#E6A23C' },
  { value: 'pdf', label: 'PDF 报告', icon: 'Reading', description: '专业分析报告', color: '#F56C6C' }
]

const isPdfFormat = computed(() => exportForm.format === 'pdf')

const dataTypes = [
  { value: 'timeseries', label: '时序数据 (Time Series)' }
]

const symbols = ref([])
const exportsList = ref([])
const loading = ref(false)
const loadingList = ref(false)
const deletingId = ref(null)

const exportFilters = reactive({
  type: '',
  symbol: '',
  q: '',
  createdRange: [],
  page: 1,
  pageSize: 10,
  total: 0
})

const symbolNameMap = {
  'USDCNY=X': '美元/人民币',
  'DX-Y.NYB': '美元指数',
  'GC=F': '黄金期货',
  'CL=F': '原油期货',
  'EURUSD=X': '欧元/美元',
  'GBPUSD=X': '英镑/美元'
}

const getSymbolLabel = (s) => `${(s.name && s.name !== s.symbol ? s.name : (symbolNameMap[s.symbol] || s.symbol))} (${s.symbol})`

const loadSymbols = async () => {
  try {
    const data = await getSymbols()
    symbols.value = data.symbols || []
  } catch (_) {}
}

const loadExports = async () => {
  loadingList.value = true
  try {
    // 列表查询支持格式、符号、关键词、创建时间和分页。
    const [cs, ce] = Array.isArray(exportFilters.createdRange) && exportFilters.createdRange.length === 2
      ? exportFilters.createdRange
      : [undefined, undefined]
    const data = await listExports({
      type: exportFilters.type || undefined,
      symbol: exportFilters.symbol || undefined,
      q: exportFilters.q || undefined,
      start: cs,
      end: ce,
      page: exportFilters.page,
      page_size: exportFilters.pageSize
    })
    exportsList.value = data.exports || []
    exportFilters.total = data.count || 0
  } catch (e) {
    console.error(e)
  } finally {
    loadingList.value = false
  }
}

const handleExport = async () => {
  if (!exportForm.symbol && exportForm.dataType === 'timeseries') {
    ElMessage.warning('请选择数据符号')
    return
  }
  
  // undefined 字段不会出现在最终 JSON 中，后端会按“不限制日期”处理。
  const start = exportForm.startDate || undefined
  const end = exportForm.endDate || undefined

  loading.value = true
  try {
    let res
    if (exportForm.format === 'pdf') {
      // 生成PDF报告
      res = await generateReport({
        symbol: exportForm.symbol,
        start_date: start,
        end_date: end,
        include_charts: exportForm.includeCharts,
        include_statistics: exportForm.includeStatistics
      })
      ElMessage.success(`PDF报告生成成功：${res.file_name}`)
    } else {
      // 导出数据文件
      res = await exportTimeseries({
        symbol: exportForm.symbol,
        start_date: start,
        end_date: end,
        format: exportForm.format,
        include_metadata: exportForm.includeMetadata
      })
      ElMessage.success(`导出成功：${res.file_name}`)
    }
    window.open(res.file_url, '_blank')
    await loadExports()
  } catch (error) {
    ElMessage.error(error.response?.data?.error || '导出失败')
  } finally {
    loading.value = false
  }
}

const handleDeleteExport = async (row) => {
  try {
    await ElMessageBox.confirm(`确认删除导出文件：${row.file_name}？`, '删除确认', { type: 'warning' })
  } catch (_) { return }
  deletingId.value = row.id
  try {
    await deleteExport({ id: row.id })
    ElMessage.success('已删除')
    await loadExports()
  } catch (error) {
    ElMessage.error(error.response?.data?.error || '删除失败')
  } finally {
    deletingId.value = null
  }
}

const handlePageChange = (p) => {
  exportFilters.page = p
  loadExports()
}

const handleSizeChange = (s) => {
  exportFilters.pageSize = s
  exportFilters.page = 1
  loadExports()
}

const searchExports = () => {
  exportFilters.page = 1
  loadExports()
}

const resetFilters = () => {
  exportFilters.type = ''
  exportFilters.symbol = ''
  exportFilters.q = ''
  exportFilters.createdRange = []
  exportFilters.page = 1
  loadExports()
}

const formatSize = (bytes) => {
  if (!bytes && bytes !== 0) return '-'
  const kb = bytes / 1024
  if (kb < 1024) return `${kb.toFixed(2)} KB`
  const mb = kb / 1024
  return `${mb.toFixed(2)} MB`
}

const formatTime = (ts) => {
  if (!ts) return '-'
  try {
    return new Date(ts).toLocaleString()
  } catch (_) { return String(ts) }
}

// 下载文件
const handleDownload = (row) => {
  // 下载接口返回文件流，直接让浏览器打开对应 URL 即可触发下载。
  window.open(`/api/export/download/?id=${row.id}`, '_blank')
}

onMounted(() => {
  loadSymbols()
  loadExports()
})
</script>

<template>
  <div class="export">
    <!-- Header Card -->
    <el-card class="header-card" shadow="never">
      <div class="header-section">
        <div class="header-info">
          <h2 class="page-title">数据导出中心</h2>
          <p class="page-description">支持 CSV、Excel、JSON 多种格式的数据导出</p>
        </div>
        <el-tag type="success" effect="dark" round size="large" class="status-badge">
          <el-icon><Select /></el-icon>
          <span>功能已就绪</span>
        </el-tag>
      </div>
    </el-card>

    <!-- Export Form Card -->
    <el-card class="content-card" shadow="never">
      <el-form :model="exportForm" label-width="100px" class="export-form">
        <div class="section-block">
          <div class="section-header">
            <h3 class="section-title">
              <span class="title-decoration"></span>
              选择导出格式
            </h3>
          </div>

          <el-row :gutter="24" class="format-selection">
            <el-col :span="8" v-for="format in exportFormats" :key="format.value">
              <div
                class="format-card"
                :class="{ 'format-card-active': exportForm.format === format.value }"
                @click="exportForm.format = format.value"
              >
                <div class="format-icon-wrapper" :style="{ background: `linear-gradient(135deg, ${format.color}20, ${format.color}10)` }">
                  <el-icon :size="32" class="format-icon" :style="{ color: format.color }">
                    <component :is="format.icon" />
                  </el-icon>
                </div>
                <div class="format-content">
                  <div class="format-label">{{ format.label }}</div>
                  <div class="format-description">{{ format.description }}</div>
                </div>
                <div class="format-check" v-if="exportForm.format === format.value">
                  <el-icon><CircleCheck /></el-icon>
                </div>
              </div>
            </el-col>
          </el-row>
        </div>

        <el-divider class="section-divider" />

        <div class="section-block">
          <div class="section-header">
            <h3 class="section-title">
              <span class="title-decoration"></span>
              配置导出选项
            </h3>
          </div>

          <el-form-item label="数据类型">
            <el-radio-group v-model="exportForm.dataType" size="large">
              <el-radio v-for="type in dataTypes" :key="type.value" :label="type.value" border>
                {{ type.label }}
              </el-radio>
            </el-radio-group>
          </el-form-item>

          <el-form-item label="数据符号" v-if="exportForm.dataType === 'timeseries'" required>
            <el-select v-model="exportForm.symbol" placeholder="请选择数据符号" style="width: 500px" filterable size="large">
              <el-option v-for="s in symbols" :key="s.symbol" :label="getSymbolLabel(s)" :value="s.symbol">
                <div class="symbol-option">
                  <span class="symbol-code">{{ s.symbol }}</span>
                  <span class="symbol-name">{{ s.name || symbolNameMap[s.symbol] }}</span>
                </div>
              </el-option>
            </el-select>
          </el-form-item>

          <el-form-item label="日期范围">
            <div class="date-range-container">
              <el-date-picker
                v-model="exportForm.startDate"
                type="date"
                placeholder="开始日期"
                format="YYYY-MM-DD"
                value-format="YYYY-MM-DD"
                style="width: 240px"
                size="large"
              />
              <span class="range-separator">至</span>
              <el-date-picker
                v-model="exportForm.endDate"
                type="date"
                placeholder="结束日期"
                format="YYYY-MM-DD"
                value-format="YYYY-MM-DD"
                style="width: 240px"
                size="large"
              />
            </div>
            <div class="form-hint">留空则导出全部数据</div>
          </el-form-item>

          <el-form-item label="元数据" v-if="!isPdfFormat">
            <el-switch v-model="exportForm.includeMetadata" size="large" />
            <span class="form-tip">导出时包含数据源、指标等元信息</span>
          </el-form-item>

          <!-- PDF 专属选项 -->
          <template v-if="isPdfFormat">
            <el-form-item label="包含图表">
              <el-switch v-model="exportForm.includeCharts" size="large" />
              <span class="form-tip">在报告中生成数据趋势图表</span>
            </el-form-item>

            <el-form-item label="统计分析">
              <el-switch v-model="exportForm.includeStatistics" size="large" />
              <span class="form-tip">包含详细的数据统计分析</span>
            </el-form-item>

            <el-alert
              title="PDF报告将包含数据摘要、趋势图表、统计分析和数据质量报告"
              type="info"
              :closable="false"
              show-icon
              class="pdf-info-alert"
            />
          </template>

          <el-form-item>
            <el-button
              type="primary"
              @click="handleExport"
              :loading="loading"
              size="large"
              class="export-button"
            >
              <el-icon v-if="!loading"><Download /></el-icon>
              <span>{{ loading ? '导出中...' : '立即导出' }}</span>
            </el-button>
          </el-form-item>
        </div>
      </el-form>
    </el-card>

    <!-- Export Records Card -->
    <el-card class="content-card" shadow="never">
      <div class="section-header">
        <h3 class="section-title">
          <span class="title-decoration"></span>
          导出记录
        </h3>
      </div>

      <div class="filter-section">
        <el-form :inline="true" class="filter-bar">
          <el-form-item label="类型">
            <el-select v-model="exportFilters.type" placeholder="全部" style="width: 140px" clearable>
              <el-option label="CSV" value="csv" />
              <el-option label="Excel" value="xlsx" />
              <el-option label="JSON" value="json" />
              <el-option label="PDF" value="pdf" />
            </el-select>
          </el-form-item>
          <el-form-item label="符号">
            <el-select v-model="exportFilters.symbol" placeholder="全部" style="width: 240px" filterable clearable>
              <el-option v-for="s in symbols" :key="s.symbol" :label="getSymbolLabel(s)" :value="s.symbol" />
            </el-select>
          </el-form-item>
          <el-form-item label="创建日期">
            <el-date-picker 
              v-model="exportFilters.createdRange" 
              type="daterange" 
              range-separator="至" 
              start-placeholder="开始日期" 
              end-placeholder="结束日期" 
              format="YYYY-MM-DD" 
              value-format="YYYY-MM-DD" 
              style="width: 240px" 
            />
          </el-form-item>
          <el-form-item>
            <el-input v-model="exportFilters.q" placeholder="文件名关键词" clearable style="width: 180px" />
          </el-form-item>
          <el-form-item>
            <el-button type="primary" @click="searchExports">查询</el-button>
            <el-button @click="resetFilters">重置</el-button>
          </el-form-item>
        </el-form>
      </div>

      <el-table :data="exportsList" v-loading="loadingList" stripe class="export-table">
        <el-table-column prop="file_name" label="文件名" min-width="200">
          <template #default="scope">
            <div class="file-name-cell">
              <el-icon class="file-icon"><Document /></el-icon>
              <span>{{ scope.row.file_name }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="export_type" label="类型" width="100">
          <template #default="scope">
            <el-tag size="small" :type="scope.row.export_type === 'csv' ? '' : scope.row.export_type === 'xlsx' ? 'success' : 'warning'">
              {{ scope.row.export_type.toUpperCase() }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="file_size" label="大小" width="120">
          <template #default="scope">
            <span class="file-size">{{ formatSize(scope.row.file_size) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建时间" width="180">
          <template #default="scope">
            <span class="date-text">{{ formatTime(scope.row.created_at) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="参数" min-width="200">
          <template #default="scope">
            <div class="params-cell">
              <el-tag size="small" v-if="scope.row.parameters?.symbol" effect="plain">{{ scope.row.parameters.symbol }}</el-tag>
              <span v-if="scope.row.parameters?.start_date || scope.row.parameters?.end_date" class="date-range">
                {{ scope.row.parameters?.start_date || 'NA' }} ~ {{ scope.row.parameters?.end_date || 'NA' }}
              </span>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="180" fixed="right">
          <template #default="scope">
            <div class="action-buttons">
              <el-button size="small" type="primary" @click="handleDownload(scope.row)">
                <el-icon><Download /></el-icon>
                下载
              </el-button>
              <el-button size="small" type="danger" plain :loading="deletingId===scope.row.id" @click="handleDeleteExport(scope.row)">
                <el-icon><Delete /></el-icon>
                删除
              </el-button>
            </div>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination-wrapper">
        <el-pagination
          layout="total, sizes, prev, pager, next"
          :total="exportFilters.total"
          :page-size="exportFilters.pageSize"
          :current-page="exportFilters.page"
          :page-sizes="[10,20,50,100]"
          @current-change="handlePageChange"
          @size-change="handleSizeChange"
        />
      </div>
    </el-card>
  </div>
</template>

<style scoped>
.export {
  max-width: 1400px;
  margin: 0 auto;
}

.header-card {
  margin-bottom: 24px;
  border: none;
  border-radius: 16px;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: white;
}

.header-section {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.header-info {
  flex: 1;
}

.page-title {
  margin: 0 0 8px 0;
  font-size: 28px;
  font-weight: 700;
  color: white;
  letter-spacing: -0.5px;
}

.page-description {
  margin: 0;
  font-size: 14px;
  color: rgba(255, 255, 255, 0.9);
  font-weight: 400;
}

.status-badge {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 0 16px;
  height: 38px;
  background: rgba(255, 255, 255, 0.2);
  border-color: rgba(255, 255, 255, 0.3);
  color: white;
  backdrop-filter: blur(10px);
}

.content-card {
  margin-bottom: 24px;
  border: none;
  border-radius: 16px;
}

.section-block {
  margin-bottom: 32px;
}

.section-block:last-child {
  margin-bottom: 0;
}

.section-header {
  margin-bottom: 24px;
}

.section-title {
  display: flex;
  align-items: center;
  gap: 12px;
  margin: 0;
  font-size: 18px;
  font-weight: 700;
  color: #1e293b;
}

.title-decoration {
  width: 4px;
  height: 20px;
  background: linear-gradient(to bottom, #667eea, #764ba2);
  border-radius: 2px;
}

.section-divider {
  margin: 32px 0;
  border-color: #f1f5f9;
}

.format-selection {
  margin-top: 16px;
}

.format-card {
  position: relative;
  border: 2px solid #e2e8f0;
  border-radius: 12px;
  padding: 24px;
  cursor: pointer;
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  background: white;
  min-height: 140px;
  display: flex;
  flex-direction: column;
}

.format-card:hover {
  border-color: #667eea;
  transform: translateY(-4px);
  box-shadow: 0 12px 24px rgba(102, 126, 234, 0.15);
}

.format-card-active {
  border-color: #667eea;
  background: linear-gradient(135deg, rgba(102, 126, 234, 0.05), rgba(118, 75, 162, 0.05));
  box-shadow: 0 8px 16px rgba(102, 126, 234, 0.1);
}

.format-icon-wrapper {
  width: 64px;
  height: 64px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 16px;
  transition: transform 0.3s;
}

.format-card:hover .format-icon-wrapper {
  transform: scale(1.1);
}

.format-content {
  flex: 1;
}

.format-label {
  font-size: 16px;
  font-weight: 600;
  color: #1e293b;
  margin-bottom: 6px;
}

.format-description {
  font-size: 13px;
  color: #64748b;
  line-height: 1.4;
}

.format-check {
  position: absolute;
  top: 16px;
  right: 16px;
  color: #667eea;
  font-size: 24px;
}

.export-form {
  max-width: 900px;
}

.symbol-option {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.symbol-code {
  font-weight: 600;
  color: #334155;
}

.symbol-name {
  font-size: 12px;
  color: #94a3b8;
}

.form-hint {
  margin-top: 8px;
  font-size: 12px;
  color: #94a3b8;
}

.date-range-container {
  display: flex;
  align-items: center;
  gap: 12px;
}

.range-separator {
  font-size: 14px;
  color: #64748b;
  font-weight: 500;
}

.form-tip {
  margin-left: 12px;
  font-size: 13px;
  color: #64748b;
}

.export-button {
  padding: 12px 32px;
  font-size: 16px;
  font-weight: 600;
  border-radius: 10px;
}

.pdf-info-alert {
  margin-top: 20px;
  margin-bottom: 10px;
  border-radius: 8px;
}

.filter-section {
  margin-bottom: 20px;
}

.filter-bar {
  padding: 16px 20px;
  background: #f8fafc;
  border-radius: 12px;
}

.export-table {
  border-radius: 12px;
  overflow: hidden;
}

.file-name-cell {
  display: flex;
  align-items: center;
  gap: 8px;
}

.file-icon {
  color: #667eea;
  font-size: 16px;
}

.file-size {
  font-weight: 600;
  color: #475569;
}

.date-text {
  color: #94a3b8;
  font-size: 13px;
}

.params-cell {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.date-range {
  font-size: 12px;
  color: #94a3b8;
}

.pagination-wrapper {
  margin-top: 24px;
  display: flex;
  justify-content: flex-end;
}

.action-buttons {
  display: flex;
  align-items: center;
  gap: 8px;
}

.action-buttons .el-button {
  padding: 6px 12px;
  font-weight: 500;
}

.action-buttons .el-button--primary {
  background: linear-gradient(135deg, #409EFF, #337ecc);
  border: none;
}

.action-buttons .el-button--danger.is-plain {
  color: #F56C6C;
  border-color: #F56C6C;
  background: rgba(245, 108, 108, 0.1);
}

.action-buttons .el-button--danger.is-plain:hover {
  color: #fff;
  background: #F56C6C;
  border-color: #F56C6C;
}

:deep(.el-table th.el-table__cell) {
  background: #f8fafc;
  color: #475569;
  font-weight: 600;
}

:deep(.el-form-item__label) {
  font-weight: 500;
  color: #475569;
}
</style>
