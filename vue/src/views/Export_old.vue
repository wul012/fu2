<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getSymbols, exportTimeseries, listExports, deleteExport } from '../api'

const exportForm = reactive({
  format: 'csv',
  dataType: 'timeseries',
  symbol: '',
  dateRange: [],
  includeMetadata: true
})

const exportFormats = [
  { value: 'csv', label: 'CSV 文件', icon: 'Document', description: '适合 Excel 和数据分析 (Excel Compatible)' },
  { value: 'xlsx', label: 'Excel 文件', icon: 'DocumentCopy', description: '用于报表和分析 (Excel Workbook)' },
  { value: 'json', label: 'JSON 文件', icon: 'Tickets', description: '结构化数据格式 (Structured Data)' }
]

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
  const [start, end] = Array.isArray(exportForm.dateRange) && exportForm.dateRange.length === 2
    ? exportForm.dateRange
    : [undefined, undefined]

  loading.value = true
  try {
    const res = await exportTimeseries({
      symbol: exportForm.symbol,
      start_date: start,
      end_date: end,
      format: exportForm.format,
      include_metadata: exportForm.includeMetadata
    })
    ElMessage.success(`导出成功：${res.file_name}`)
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
              <span class="title-icon"></span>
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
                <div class="format-icon-wrapper">
                  <el-icon :size="32" class="format-icon">
                    <component :is="format.icon" />
                  </el-icon>
                </div>
                <div class="format-content">
                  <div class="format-label">{{ format.label }}</div>
                  <div class="format-description">{{ format.description }}</div>
                </div>
                <div class="format-check" v-if="exportForm.format === format.value">
                  <el-icon><Select /></el-icon>
                </div>
              </div>
            </el-col>
          </el-row>
        </div>

        <el-divider class="section-divider" />

        <div class="section-block">
          <div class="section-header">
            <h3 class="section-title">
              <span class="title-icon"></span>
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
            <el-date-picker
              v-model="exportForm.dateRange"
              type="daterange"
              range-separator="至"
              start-placeholder="开始日期"
              end-placeholder="结束日期"
              format="YYYY-MM-DD"
              value-format="YYYY-MM-DD"
              style="width: 500px"
              size="large"
            />
            <div class="form-hint">留空则导出全部数据</div>
          </el-form-item>

          <el-form-item label="元数据">
            <el-switch v-model="exportForm.includeMetadata" size="large" />
            <span class="form-tip">导出时包含数据源、指标等元信息</span>
          </el-form-item>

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
          <span class="title-icon"></span>
          导出记录
        </h3>
      </div>

      <div class="filter-section"

      <h3 class="section-title">导出记录</h3>

      <el-form :inline="true" class="filter-bar">
        <el-form-item label="类型">
          <el-select v-model="exportFilters.type" placeholder="全部" style="width: 140px" clearable>
            <el-option label="CSV" value="csv" />
            <el-option label="Excel" value="xlsx" />
            <el-option label="JSON" value="json" />
          </el-select>
        </el-form-item>
        <el-form-item label="符号">
          <el-select v-model="exportFilters.symbol" placeholder="全部" style="width: 260px" filterable clearable>
            <el-option v-for="s in symbols" :key="s.symbol" :label="getSymbolLabel(s)" :value="s.symbol" />
          </el-select>
        </el-form-item>
        <el-form-item label="创建日期">
          <el-date-picker v-model="exportFilters.createdRange" type="daterange" range-separator="至" start-placeholder="开始日期" end-placeholder="结束日期" format="YYYY-MM-DD" value-format="YYYY-MM-DD" style="width: 260px" />
        </el-form-item>
        <el-form-item>
          <el-input v-model="exportFilters.q" placeholder="文件名关键词" clearable style="width: 220px" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="searchExports">查询</el-button>
          <el-button @click="resetFilters">重置</el-button>
        </el-form-item>
      </el-form>
      <el-table :data="exportsList" v-loading="loadingList" style="width:100%">
        <el-table-column prop="file_name" label="文件名" />
        <el-table-column prop="export_type" label="类型" width="100" />
        <el-table-column prop="file_size" label="大小" width="140">
          <template #default="scope">
            {{ formatSize(scope.row.file_size) }}
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="创建时间" width="200">
          <template #default="scope">
            {{ formatTime(scope.row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column label="参数" min-width="240">
          <template #default="scope">
            <span v-if="scope.row.parameters?.symbol">{{ scope.row.parameters.symbol }}</span>
            <span v-if="scope.row.parameters?.start_date || scope.row.parameters?.end_date" style="margin-left:6px; color:#909399;">
              [{{ scope.row.parameters?.start_date || 'NA' }} ~ {{ scope.row.parameters?.end_date || 'NA' }}]
            </span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="180">
          <template #default="scope">
            <el-button size="small" type="primary" @click="window.open(`/api/export/download/?id=${scope.row.id}`, '_blank')">下载</el-button>
            <el-button size="small" type="danger" plain :loading="deletingId===scope.row.id" @click="handleDeleteExport(scope.row)" style="margin-left:8px;">删除</el-button>
          </template>
        </el-table-column>
      </el-table>

      <div style="margin-top: 10px; text-align: right;">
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

      <el-divider />

      <div class="export-features">
        <h3 class="section-title">计划功能</h3>

        <el-row :gutter="20">
          <el-col :span="8">
            <el-card shadow="hover">
              <div class="feature-item">
                <el-icon size="24" color="#409EFF"><Download /></el-icon>
                <h4>多格式导出</h4>
                <p>支持 CSV、Excel、JSON、PNG、PDF 等多种格式</p>
              </div>
            </el-card>
          </el-col>

          <el-col :span="8">
            <el-card shadow="hover">
              <div class="feature-item">
                <el-icon size="24" color="#67C23A"><DocumentCopy /></el-icon>
                <h4>批量导出</h4>
                <p>一次性导出多个数据系列或分析结果</p>
              </div>
            </el-card>
          </el-col>

          <el-col :span="8">
            <el-card shadow="hover">
              <div class="feature-item">
                <el-icon size="24" color="#E6A23C"><Tickets /></el-icon>
                <h4>自动报告</h4>
                <p>生成包含图表和分析摘要的 PDF 报告</p>
              </div>
            </el-card>
          </el-col>
        </el-row>
      </div>
    </el-card>
  </div>
</template>

<style scoped>
.export {
  min-height: calc(100vh - 120px);
  max-width: 1200px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.info-alert {
  margin-bottom: 24px;
}

.section-title {
  margin: 24px 0 16px 0;
  font-size: 18px;
  color: #303133;
}

.export-form {
  max-width: 800px;
}

.format-card {
  border: 2px solid #dcdfe6;
  border-radius: 8px;
  padding: 20px;
  text-align: center;
  cursor: pointer;
  transition: all 0.3s;
  height: 160px;
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
}

.format-card:hover {
  border-color: #409eff;
  box-shadow: 0 2px 12px 0 rgba(64, 158, 255, 0.2);
}

.format-card-active {
  border-color: #409eff;
  background-color: #ecf5ff;
}

.format-icon {
  margin-bottom: 12px;
  color: #409eff;
}

.format-label {
  font-size: 16px;
  font-weight: bold;
  color: #303133;
  margin-bottom: 8px;
}

.format-description {
  font-size: 12px;
  color: #909399;
  line-height: 1.4;
}

.form-tip {
  margin-left: 12px;
  font-size: 12px;
  color: #909399;
}

.export-features {
  margin-top: 24px;
}

.feature-item {
  text-align: center;
  padding: 16px;
}

.feature-item h4 {
  margin: 12px 0 8px 0;
  font-size: 16px;
  color: #303133;
}

.feature-item p {
  margin: 0;
  font-size: 13px;
  color: #606266;
  line-height: 1.6;
}

/* helpers */
</style>

<script>
export default {
  methods: {
    formatSize(bytes) {
      if (!bytes && bytes !== 0) return '-'
      const kb = bytes / 1024
      if (kb < 1024) return `${kb.toFixed(2)} KB`
      const mb = kb / 1024
      return `${mb.toFixed(2)} MB`
    },
    formatTime(ts) {
      if (!ts) return '-'
      try {
        return new Date(ts).toLocaleString()
      } catch (_) { return String(ts) }
    }
  }
}
</script>
