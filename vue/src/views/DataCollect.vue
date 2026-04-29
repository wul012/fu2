<script setup>
import { ref, reactive } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { collectData, clearTimeseriesData, clearEtlRuns } from '../api'

const activeTab = ref('yfinance')
const loading = ref(false)

// YFinance 表单
// reactive 适合表单对象：模板中 v-model 修改字段时会自动触发页面更新。
const yfinanceForm = reactive({
  symbols: ['USDCNY=X'],
  start_date: '',
  end_date: ''
})

// WorldBank 表单
const worldbankForm = reactive({
  country_code: 'USA',
  indicators: ['NY.GDP.MKTP.KD.ZG', 'FP.CPI.TOTL.ZG'],
  start_year: 2010,
  end_year: 2023
})

// 可用符号选项（仅移除 黄金/美元 XAUUSD=X）
const symbolOptions = [
  { value: 'USDCNY=X', label: '美元/人民币 (USDCNY=X)' },
  { value: 'DX-Y.NYB', label: '美元指数 (DX-Y.NYB)' },
  { value: 'GC=F', label: '黄金期货 (GC=F)' },
  { value: 'CL=F', label: '原油期货 (CL=F)' },
  { value: 'EURUSD=X', label: '欧元/美元 (EURUSD=X)' },
  { value: 'GBPUSD=X', label: '英镑/美元 (GBPUSD=X)' }
]

// 宏观指标选项
const indicatorOptions = [
  { value: 'NY.GDP.MKTP.KD.ZG', label: 'GDP实际增长率 (GDP Growth)' },
  { value: 'FP.CPI.TOTL.ZG', label: 'CPI通胀率 (Inflation)' },
  { value: 'SL.UEM.TOTL.ZS', label: '失业率 (Unemployment Rate)' },
  { value: 'NY.GDP.MKTP.CD', label: 'GDP当前美元 (GDP Current USD)' }
]

// 国家代码选项
const countryOptions = [
  { value: 'USA', label: '美国 (USA)' },
  { value: 'CHN', label: '中国 (CHN)' },
  { value: 'JPN', label: '日本 (JPN)' },
  { value: 'DEU', label: '德国 (DEU)' },
  { value: 'GBR', label: '英国 (GBR)' }
]

const result = ref(null)

const clearing = reactive({ selected: false, all: false, runs: false })

// 提交 YFinance 采集
const submitYFinance = async () => {
  if (yfinanceForm.symbols.length === 0) {
    ElMessage.warning('请至少选择一个符号')
    return
  }

  // loading 用于禁用按钮并显示加载态，防止用户重复点击。
  loading.value = true
  try {
    const data = await collectData({
      source_type: 'yfinance',
      parameters: {
        symbols: yfinanceForm.symbols,
        start_date: yfinanceForm.start_date || undefined,
        end_date: yfinanceForm.end_date || undefined
      }
    })

    result.value = data
    ElMessage.success(`采集成功！处理了 ${data.records_processed} 条记录`)
  } catch (error) {
    console.error('采集失败:', error)
    result.value = null
  } finally {
    loading.value = false
  }
}

// 提交 WorldBank 采集
const submitWorldBank = async () => {
  if (worldbankForm.indicators.length === 0) {
    ElMessage.warning('请至少选择一个指标')
    return
  }

  loading.value = true
  try {
    const data = await collectData({
      source_type: 'worldbank',
      parameters: {
        country_code: worldbankForm.country_code,
        indicators: worldbankForm.indicators,
        start_year: worldbankForm.start_year,
        end_year: worldbankForm.end_year
      }
    })

    result.value = data
    ElMessage.success(`采集成功！处理了 ${data.records_processed} 条记录`)
  } catch (error) {
    console.error('采集失败:', error)
    result.value = null
  } finally {
    loading.value = false
  }
}

// 初始化日期（默认最近一年）
const initDates = () => {
  // 日期选择器需要 YYYY-MM-DD 字符串，toISOString 后截取日期部分即可。
  const end = new Date()
  const start = new Date()
  start.setFullYear(start.getFullYear() - 1)
  
  yfinanceForm.end_date = end.toISOString().split('T')[0]
  yfinanceForm.start_date = start.toISOString().split('T')[0]
}

initDates()

const handleClearSelectedData = async () => {
  if (!yfinanceForm.symbols || yfinanceForm.symbols.length === 0) {
    ElMessage.warning('请先选择要清空的符号')
    return
  }
  try {
    // 危险操作先弹确认框，避免误删数据库中的时序数据。
    await ElMessageBox.confirm(`将清空以下符号的全部时序数据：\n${yfinanceForm.symbols.join(', ')}`, '确认清空', { type: 'warning' })
  } catch (_) { return }
  clearing.selected = true
  try {
    const res = await clearTimeseriesData({ symbols: yfinanceForm.symbols })
    ElMessage.success(`已清空 ${res.affected_symbols?.length || 0} 个符号，共 ${res.deleted_rows || 0} 行`)
  } catch (error) {
    ElMessage.error(error.response?.data?.error || '清空失败')
  } finally {
    clearing.selected = false
  }
}

const handleClearAllData = async () => {
  try {
    await ElMessageBox.confirm('将清空所有时序数据，且重置统计字段。是否继续？', '确认清空全部', { type: 'warning' })
  } catch (_) { return }
  clearing.all = true
  try {
    const res = await clearTimeseriesData({})
    ElMessage.success(`已清空全部时序数据，共 ${res.deleted_rows || 0} 行`)
  } catch (error) {
    ElMessage.error(error.response?.data?.error || '清空失败')
  } finally {
    clearing.all = false
  }
}

const handleClearAllRuns = async () => {
  try {
    await ElMessageBox.confirm('将删除所有采集记录（ETL 运行日志）。是否继续？', '确认删除记录', { type: 'warning' })
  } catch (_) { return }
  clearing.runs = true
  try {
    const res = await clearEtlRuns({})
    ElMessage.success(`已删除采集记录 ${res.deleted_rows || 0} 条`)
  } catch (error) {
    ElMessage.error(error.response?.data?.error || '删除失败')
  } finally {
    clearing.runs = false
  }
}
</script>

<template>
  <div class="data-collect">
    <el-card>
      <template #header>
        <div class="card-header">
          <span>数据采集</span>
          <div>
            <el-tag>选择数据源并配置参数</el-tag>
            <el-button size="small" style="margin-left: 8px;" @click="handleClearSelectedData" :loading="clearing.selected">清空已选符号数据</el-button>
            <el-button size="small" type="warning" plain style="margin-left: 8px;" @click="handleClearAllData" :loading="clearing.all">清空全部数据</el-button>
            <el-button size="small" type="danger" plain style="margin-left: 8px;" @click="handleClearAllRuns" :loading="clearing.runs">清空采集记录</el-button>
          </div>
        </div>
      </template>

      <el-tabs v-model="activeTab">
        <!-- YFinance 标签页 -->
        <el-tab-pane label="雅虎财经 (Yahoo Finance)" name="yfinance">
          <el-form :model="yfinanceForm" label-width="120px" class="collect-form">
            <el-form-item label="选择符号">
              <el-select
                v-model="yfinanceForm.symbols"
                multiple
                filterable
                placeholder="请选择要采集的符号"
                style="width: 100%"
              >
                <el-option
                  v-for="item in symbolOptions"
                  :key="item.value"
                  :label="item.label"
                  :value="item.value"
                />
              </el-select>
              <div class="form-tip">支持汇率、黄金、指数等金融数据 (Forex, Gold, Index, etc.)</div>
            </el-form-item>

            <el-form-item label="开始日期">
              <el-date-picker
                v-model="yfinanceForm.start_date"
                type="date"
                placeholder="选择开始日期"
                format="YYYY-MM-DD"
                value-format="YYYY-MM-DD"
                style="width: 100%"
              />
            </el-form-item>

            <el-form-item label="结束日期">
              <el-date-picker
                v-model="yfinanceForm.end_date"
                type="date"
                placeholder="选择结束日期"
                format="YYYY-MM-DD"
                value-format="YYYY-MM-DD"
                style="width: 100%"
              />
            </el-form-item>

            <el-form-item>
              <el-button
                type="primary"
                @click="submitYFinance"
                :loading="loading"
                icon="Download"
              >
                开始采集
              </el-button>
            </el-form-item>
          </el-form>
        </el-tab-pane>

        <!-- WorldBank 标签页 -->
        <el-tab-pane label="世界银行 (World Bank)" name="worldbank">
          <el-form :model="worldbankForm" label-width="120px" class="collect-form">
            <el-form-item label="国家/地区">
              <el-select
                v-model="worldbankForm.country_code"
                placeholder="请选择国家"
                style="width: 100%"
              >
                <el-option
                  v-for="item in countryOptions"
                  :key="item.value"
                  :label="item.label"
                  :value="item.value"
                />
              </el-select>
            </el-form-item>

            <el-form-item label="宏观指标">
              <el-select
                v-model="worldbankForm.indicators"
                multiple
                filterable
                placeholder="请选择指标"
                style="width: 100%"
              >
                <el-option
                  v-for="item in indicatorOptions"
                  :key="item.value"
                  :label="item.label"
                  :value="item.value"
                />
              </el-select>
              <div class="form-tip">GDP、CPI、失业率等宏观经济指标 (Macroeconomic Indicators)</div>
            </el-form-item>

            <el-row :gutter="20">
              <el-col :span="12">
                <el-form-item label="开始年份">
                  <el-input-number
                    v-model="worldbankForm.start_year"
                    :min="1960"
                    :max="2024"
                    style="width: 100%"
                  />
                </el-form-item>
              </el-col>

              <el-col :span="12">
                <el-form-item label="结束年份">
                  <el-input-number
                    v-model="worldbankForm.end_year"
                    :min="1960"
                    :max="2024"
                    style="width: 100%"
                  />
                </el-form-item>
              </el-col>
            </el-row>

            <el-form-item>
              <el-button
                type="primary"
                @click="submitWorldBank"
                :loading="loading"
                icon="Download"
              >
                开始采集
              </el-button>
            </el-form-item>
          </el-form>
        </el-tab-pane>
      </el-tabs>

      <!-- 采集结果 -->
      <el-divider v-if="result" />
      
      <div v-if="result" class="result-section">
        <h3>采集结果</h3>
        
        <el-alert
          :type="result.status === 'success' ? 'success' : 'error'"
          :title="`状态: ${result.status}`"
          :description="`任务ID: ${result.task_id} | 处理记录数: ${result.records_processed}`"
          show-icon
          :closable="false"
        />

        <el-card v-if="result.log" class="log-card">
          <template #header>
            <span>详细日志</span>
          </template>
          <pre class="log-content">{{ result.log }}</pre>
        </el-card>
      </div>
    </el-card>
  </div>
</template>

<style scoped>
.data-collect {
  max-width: 900px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.collect-form {
  max-width: 600px;
  margin-top: 20px;
}

.form-tip {
  font-size: 12px;
  color: #909399;
  margin-top: 4px;
}

.result-section {
  margin-top: 20px;
}

.result-section h3 {
  margin: 0 0 16px 0;
  font-size: 16px;
  color: #303133;
}

.log-card {
  margin-top: 16px;
}

.log-content {
  margin: 0;
  padding: 12px;
  background-color: #f5f7fa;
  border-radius: 4px;
  font-size: 12px;
  line-height: 1.6;
  max-height: 300px;
  overflow-y: auto;
}
</style>
