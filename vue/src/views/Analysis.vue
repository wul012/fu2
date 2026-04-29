<script setup>
import { ref, onMounted, onBeforeUnmount, nextTick } from 'vue'
import { ElMessage } from 'element-plus'
import { getSymbols, calculateCorrelation } from '../api'
import * as echarts from 'echarts'

const loading = ref(false)
const symbols = ref([])
const selectedSymbols = ref([])
const dateRange = ref([])
const correlationData = ref(null)

let heatmapInstance = null

// 统一符号显示：中文名称 (SYMBOL)
const symbolNameMap = {
  'USDCNY=X': '美元/人民币',
  'DX-Y.NYB': '美元指数',
  'GC=F': '黄金期货',
  'CL=F': '原油期货',
  'EURUSD=X': '欧元/美元',
  'GBPUSD=X': '英镑/美元'
}
const getNameBySymbol = (sym) => {
  const found = symbols.value.find(s => s.symbol === sym)
  return (found && found.name && found.name !== found.symbol) ? found.name : (symbolNameMap[sym] || sym)
}
const getSymbolLabel = (s) => `${getNameBySymbol(s.symbol)} (${s.symbol})`
const getSymbolLabelBySym = (sym) => `${getNameBySymbol(sym)} (${sym})`

// 获取符号列表
const loadSymbols = async () => {
  try {
    // 页面打开时先加载可分析的符号，默认由用户手动选择参与分析的序列。
    const data = await getSymbols()
    symbols.value = data.symbols || []
  } catch (error) {
    console.error('获取符号列表失败:', error)
  }
}

// 计算相关性
const analyzeCorrelation = async () => {
  if (selectedSymbols.value.length < 2) {
    ElMessage.warning('请至少选择2个数据系列')
    return
  }

  loading.value = true
  try {
    // 后端需要 symbols 数组，并可选 start_date/end_date。
    const params = {
      symbols: selectedSymbols.value
    }

    if (dateRange.value && dateRange.value.length === 2) {
      params.start_date = dateRange.value[0]
      params.end_date = dateRange.value[1]
    }

    const data = await calculateCorrelation(params)
    correlationData.value = data

    await nextTick()
    renderHeatmap(data)

    ElMessage.success('相关性分析完成')
  } catch (error) {
    console.error('分析失败:', error)
    
    // 显示详细错误信息
    if (error.response?.data) {
      const errorData = error.response.data
      let message = errorData.error || '分析失败'
      
      // 如果有建议，显示建议
      if (errorData.suggestion) {
        message += '\n\n💡 ' + errorData.suggestion
      }
      
      // 如果有空符号列表，特别提示
      if (errorData.empty_symbols) {
        message += '\n\n❌ 无数据: ' + errorData.empty_symbols.join(', ')
      }
      
      ElMessage({
        message: message,
        type: 'error',
        duration: 8000,
        dangerouslyUseHTMLString: false,
        showClose: true
      })
    } else {
      ElMessage.error('相关性分析失败，请检查数据')
    }
  } finally {
    loading.value = false
  }
}

// 渲染热力图
const renderHeatmap = (data) => {
  const chartDom = document.getElementById('correlationHeatmap')
  if (!chartDom) return

  if (heatmapInstance) {
    heatmapInstance.dispose()
  }

  heatmapInstance = echarts.init(chartDom)

  // 准备热力图数据：把相关性矩阵转换成 ECharts heatmap 的 [x, y, value]。
  const matrix = data.correlation_matrix
  const symbolList = data.symbols
  const axisLabels = symbolList.map(s => getSymbolLabelBySym(s))

  const heatmapData = []
  matrix.forEach((row, i) => {
    Object.entries(row.correlations).forEach(([symbol, value], j) => {
      heatmapData.push([j, i, value.toFixed(4)])
    })
  })

  const option = {
    title: {
      text: '相关性矩阵热力图',
      left: 'center'
    },
    tooltip: {
      position: 'top',
      formatter: function(params) {
        return `${axisLabels[params.data[0]]} vs ${axisLabels[params.data[1]]}<br/>相关系数: ${params.data[2]}`
      }
    },
    grid: {
      left: '18%',
      right: '12%',
      top: '12%',
      bottom: '25%',
      containLabel: false
    },
    xAxis: {
      type: 'category',
      data: axisLabels,
      splitArea: {
        show: true
      },
      axisLabel: {
        rotate: 45,
        interval: 0,
        fontSize: 11
      }
    },
    yAxis: {
      type: 'category',
      data: axisLabels,
      splitArea: {
        show: true
      },
      axisLabel: {
        fontSize: 11
      }
    },
    visualMap: {
      min: -1,
      max: 1,
      calculable: true,
      orient: 'vertical',
      right: '2%',
      top: 'center',
      itemHeight: 200,
      text: ['强正相关', '强负相关'],
      textStyle: {
        fontSize: 11
      },
      inRange: {
        color: ['#313695', '#4575b4', '#74add1', '#abd9e9', '#e0f3f8', '#ffffbf', '#fee090', '#fdae61', '#f46d43', '#d73027', '#a50026']
      }
    },
    series: [
      {
        name: '相关性',
        type: 'heatmap',
        data: heatmapData,
        label: {
          show: true
        },
        emphasis: {
          itemStyle: {
            shadowBlur: 10,
            shadowColor: 'rgba(0, 0, 0, 0.5)'
          }
        }
      }
    ]
  }

  heatmapInstance.setOption(option)
}

// 获取相关性强度描述
const getCorrelationStrength = (value) => {
  // 根据相关系数绝对值给出简单文字解释，帮助非技术用户理解。
  const abs = Math.abs(value)
  if (abs >= 0.8) return { text: '强相关', type: 'danger' }
  if (abs >= 0.5) return { text: '中等相关', type: 'warning' }
  if (abs >= 0.3) return { text: '弱相关', type: 'info' }
  return { text: '极弱相关', type: '' }
}

// 窗口调整大小处理函数
const handleResize = () => {
  if (heatmapInstance) {
    heatmapInstance.resize()
  }
}

onMounted(() => {
  loadSymbols()
  window.addEventListener('resize', handleResize)
})

// 组件销毁时清理
onBeforeUnmount(() => {
  // 页面离开时释放图表和窗口监听。
  // 移除事件监听器
  window.removeEventListener('resize', handleResize)
  
  // 销毁图表实例
  if (heatmapInstance) {
    heatmapInstance.dispose()
    heatmapInstance = null
  }
})
</script>

<template>
  <div class="analysis">
    <el-card class="control-card">
      <el-row :gutter="20">
        <el-col :span="12">
          <el-select
            v-model="selectedSymbols"
            multiple
            filterable
            placeholder="选择数据系列（至少2个）"
            style="width: 100%"
          >
            <el-option
              v-for="symbol in symbols"
              :key="symbol.symbol"
              :label="getSymbolLabel(symbol)"
              :value="symbol.symbol"
            />
          </el-select>
        </el-col>

        <el-col :span="8">
          <el-date-picker
            v-model="dateRange"
            type="daterange"
            range-separator="至"
            start-placeholder="开始日期"
            end-placeholder="结束日期"
            format="YYYY-MM-DD"
            value-format="YYYY-MM-DD"
            style="width: 100%"
          />
        </el-col>

        <el-col :span="4">
          <el-button
            type="primary"
            @click="analyzeCorrelation"
            :loading="loading"
            icon="DataAnalysis"
            style="width: 100%"
          >
            分析
          </el-button>
        </el-col>
      </el-row>
    </el-card>

    <!-- 热力图 -->
    <el-card v-loading="loading" class="chart-card">
      <div id="correlationHeatmap" class="chart-container"></div>
      
      <div v-if="!correlationData" class="empty-chart">
        <el-empty description="请选择数据系列并进行分析">
          <el-button type="primary" @click="analyzeCorrelation" v-if="selectedSymbols.length >= 2">
            开始分析
          </el-button>
        </el-empty>
      </div>
    </el-card>

    <!-- 相关性表格 -->
    <el-card v-if="correlationData" class="table-card">
      <template #header>
        <div class="card-header">
          <span>相关性详情</span>
          <el-tag>数据点: {{ correlationData.data_points }}</el-tag>
        </div>
      </template>

      <el-table
        :data="correlationData.correlation_matrix"
        border
        style="width: 100%"
      >
        <el-table-column prop="symbol" label="符号" width="150" fixed />
        <el-table-column
          v-for="symbol in correlationData.symbols"
          :key="symbol"
          :label="symbol"
          align="center"
        >
          <template #default="scope">
            <div class="correlation-cell">
              <span :class="getCorrelationValue(scope.row.correlations[symbol])">
                {{ scope.row.correlations[symbol].toFixed(4) }}
              </span>
              <el-tag
                size="small"
                :type="getCorrelationStrength(scope.row.correlations[symbol]).type"
                class="strength-tag"
              >
                {{ getCorrelationStrength(scope.row.correlations[symbol]).text }}
              </el-tag>
            </div>
          </template>
        </el-table-column>
      </el-table>

      <el-divider />

      <div class="analysis-tips">
        <h4>相关性解读</h4>
        <ul>
          <li><strong>正相关 (> 0)</strong>: 两个变量同向变动</li>
          <li><strong>负相关 (< 0)</strong>: 两个变量反向变动</li>
          <li><strong>|相关系数| ≥ 0.8</strong>: 强相关</li>
          <li><strong>0.5 ≤ |相关系数| < 0.8</strong>: 中等相关</li>
          <li><strong>0.3 ≤ |相关系数| < 0.5</strong>: 弱相关</li>
          <li><strong>|相关系数| < 0.3</strong>: 极弱相关或不相关</li>
        </ul>
      </div>
    </el-card>
  </div>
</template>

<script>
export default {
  methods: {
    getCorrelationValue(value) {
      if (value >= 0.5) return 'positive-strong'
      if (value >= 0) return 'positive-weak'
      if (value >= -0.5) return 'negative-weak'
      return 'negative-strong'
    }
  }
}
</script>

<style scoped>
.analysis {
  min-height: calc(100vh - 120px);
}

.control-card {
  margin-bottom: 20px;
}

.chart-card {
  margin-bottom: 20px;
  min-height: 500px;
}

.chart-container {
  width: 100%;
  height: 500px;
}

.empty-chart {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 500px;
}

.table-card {
  margin-bottom: 20px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.correlation-cell {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
}

.correlation-cell span {
  font-weight: bold;
  font-size: 14px;
}

.positive-strong {
  color: #f56c6c;
}

.positive-weak {
  color: #e6a23c;
}

.negative-weak {
  color: #909399;
}

.negative-strong {
  color: #409eff;
}

.strength-tag {
  font-size: 10px;
}

.analysis-tips {
  padding: 16px;
  background-color: #f5f7fa;
  border-radius: 4px;
}

.analysis-tips h4 {
  margin: 0 0 12px 0;
  color: #303133;
}

.analysis-tips ul {
  margin: 0;
  padding-left: 20px;
  color: #606266;
  line-height: 1.8;
}
</style>
