<script setup>
import { ref, reactive, onMounted, onBeforeUnmount, nextTick } from 'vue'
import { ElMessage } from 'element-plus'
import { getSymbols, getTimeSeries } from '../api'
import * as echarts from 'echarts'

const loading = ref(false)
const symbols = ref([])
const selectedSymbol = ref('')
const dateRange = ref([])
const chartData = ref(null)

// ECharts 实例保存在普通变量中，不需要放进 ref；
// Vue 不需要追踪它的内部变化，只要在页面销毁时 dispose。
let chartInstance = null

const symbolNameMap = {
  'USDCNY=X': '美元/人民币',
  'DX-Y.NYB': '美元指数',
  'GC=F': '黄金期货',
  'CL=F': '原油期货',
  'EURUSD=X': '欧元/美元',
  'GBPUSD=X': '英镑/美元'
}
const getSymbolLabel = (s) => `${(s.name && s.name !== s.symbol ? s.name : (symbolNameMap[s.symbol] || s.symbol))} (${s.symbol})`

// 获取符号列表
const loadSymbols = async () => {
  try {
    // 符号列表来自后端数据库，只会显示已经采集过且 active 的序列。
    const data = await getSymbols()
    symbols.value = data.symbols || []
    if (symbols.value.length > 0) {
      selectedSymbol.value = symbols.value[0].symbol
      // 初始化日期范围
      const symbol = symbols.value[0]
      if (symbol.start_date && symbol.end_date) {
        dateRange.value = [symbol.start_date, symbol.end_date]
      }
    }
  } catch (error) {
    console.error('获取符号列表失败:', error)
  }
}

// 加载图表数据
const loadChartData = async () => {
  if (!selectedSymbol.value) {
    ElMessage.warning('请选择数据系列')
    return
  }

  loading.value = true
  try {
    // 组装 GET 查询参数；日期范围为空时只按 symbol 查询全部数据。
    const params = {
      symbol: selectedSymbol.value
    }
    
    if (dateRange.value && dateRange.value.length === 2) {
      params.start_date = dateRange.value[0]
      params.end_date = dateRange.value[1]
    }

    const data = await getTimeSeries(params)
    chartData.value = data
    
    await nextTick()
    renderChart(data)
    
    ElMessage.success('数据加载成功')
  } catch (error) {
    console.error('加载数据失败:', error)
  } finally {
    loading.value = false
  }
}

// 渲染图表
const renderChart = (data) => {
  const chartDom = document.getElementById('timeSeriesChart')
  if (!chartDom) return

  // 重新渲染前销毁旧实例，避免重复初始化导致内存泄漏。
  if (chartInstance) {
    chartInstance.dispose()
  }

  chartInstance = echarts.init(chartDom)

  // 处理数据
  const dates = data.data.map(item => item.date)
  const values = data.data.map(item => parseFloat(item.value))
  
  // 检查是否有 OHLC 数据；有则画 K 线图，否则画普通折线图。
  const hasOHLC = data.data.some(item => item.open_value && item.high_value && item.low_value && item.close_value)

  let option

  if (hasOHLC) {
    // K线图
    const ohlcData = data.data.map(item => [
      parseFloat(item.open_value),
      parseFloat(item.close_value),
      parseFloat(item.low_value),
      parseFloat(item.high_value)
    ])

    const volumes = data.data.map(item => item.volume || 0)

    option = {
      title: {
        text: `${data.name} (${data.symbol})`,
        left: 'center'
      },
      tooltip: {
        trigger: 'axis',
        axisPointer: {
          type: 'cross'
        }
      },
      legend: {
        data: ['K线', '成交量'],
        top: 30
      },
      grid: [
        {
          left: '10%',
          right: '10%',
          top: '15%',
          height: '50%'
        },
        {
          left: '10%',
          right: '10%',
          top: '70%',
          height: '15%'
        }
      ],
      xAxis: [
        {
          type: 'category',
          data: dates,
          gridIndex: 0,
          axisLabel: { show: false }
        },
        {
          type: 'category',
          data: dates,
          gridIndex: 1
        }
      ],
      yAxis: [
        {
          scale: true,
          gridIndex: 0,
          splitLine: { show: true }
        },
        {
          scale: true,
          gridIndex: 1,
          splitNumber: 2,
          axisLabel: { show: false },
          axisLine: { show: false },
          axisTick: { show: false },
          splitLine: { show: false }
        }
      ],
      dataZoom: [
        {
          type: 'inside',
          xAxisIndex: [0, 1],
          start: 0,
          end: 100
        },
        {
          show: true,
          xAxisIndex: [0, 1],
          type: 'slider',
          bottom: '5%',
          start: 0,
          end: 100
        }
      ],
      series: [
        {
          name: 'K线',
          type: 'candlestick',
          data: ohlcData,
          xAxisIndex: 0,
          yAxisIndex: 0,
          itemStyle: {
            color: '#ef232a',
            color0: '#14b143',
            borderColor: '#ef232a',
            borderColor0: '#14b143'
          }
        },
        {
          name: '成交量',
          type: 'bar',
          data: volumes,
          xAxisIndex: 1,
          yAxisIndex: 1,
          itemStyle: {
            color: function(params) {
              const dataIndex = params.dataIndex
              if (dataIndex === 0) return '#14b143'
              const currentClose = ohlcData[dataIndex][1]
              const prevClose = ohlcData[dataIndex - 1][1]
              return currentClose >= prevClose ? '#ef232a' : '#14b143'
            }
          }
        }
      ]
    }
  } else {
    // 折线图
    option = {
      title: {
        text: `${data.name} (${data.symbol})`,
        left: 'center'
      },
      tooltip: {
        trigger: 'axis',
        axisPointer: {
          type: 'cross'
        }
      },
      grid: {
        left: '10%',
        right: '10%',
        top: '15%',
        bottom: '15%'
      },
      xAxis: {
        type: 'category',
        data: dates,
        boundaryGap: false
      },
      yAxis: {
        type: 'value',
        scale: true
      },
      dataZoom: [
        {
          type: 'inside',
          start: 0,
          end: 100
        },
        {
          start: 0,
          end: 100
        }
      ],
      series: [
        {
          name: data.name,
          type: 'line',
          data: values,
          smooth: true,
          symbol: 'circle',
          symbolSize: 4,
          lineStyle: {
            width: 2
          },
          areaStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: 'rgba(64, 158, 255, 0.5)' },
              { offset: 1, color: 'rgba(64, 158, 255, 0.1)' }
            ])
          }
        }
      ]
    }
  }

  chartInstance.setOption(option)
}

// 窗口调整大小处理函数
const handleResize = () => {
  if (chartInstance) {
    chartInstance.resize()
  }
}

onMounted(() => {
  loadSymbols()
  window.addEventListener('resize', handleResize)
})

// 组件销毁时清理
onBeforeUnmount(() => {
  // 移除事件监听器
  window.removeEventListener('resize', handleResize)
  
  // 销毁图表实例，否则切换页面后旧 canvas 仍会占用内存。
  if (chartInstance) {
    chartInstance.dispose()
    chartInstance = null
  }
})
</script>

<template>
  <div class="visualization">
    <el-card class="control-card">
      <el-row :gutter="20">
        <el-col :span="8">
          <el-select
            v-model="selectedSymbol"
            placeholder="选择数据系列"
            style="width: 100%"
            filterable
          >
            <el-option
              v-for="symbol in symbols"
              :key="symbol.symbol"
              :label="getSymbolLabel(symbol)"
              :value="symbol.symbol"
            />
          </el-select>
        </el-col>

        <el-col :span="10">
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

        <el-col :span="6">
          <el-button
            type="primary"
            @click="loadChartData"
            :loading="loading"
            icon="Search"
            style="width: 100%"
          >
            加载数据
          </el-button>
        </el-col>
      </el-row>
    </el-card>

    <el-card v-loading="loading" class="chart-card">
      <div id="timeSeriesChart" class="chart-container"></div>
      
      <div v-if="!chartData" class="empty-chart">
        <el-empty description="请选择数据系列并加载数据">
          <el-button type="primary" @click="loadChartData" v-if="selectedSymbol">
            加载数据
          </el-button>
        </el-empty>
      </div>
    </el-card>

    <!-- 数据统计 -->
    <el-card v-if="chartData" class="stats-card">
      <template #header>
        <span>数据统计</span>
      </template>
      
      <el-descriptions :column="4" border>
        <el-descriptions-item label="符号">{{ chartData.symbol }}</el-descriptions-item>
        <el-descriptions-item label="名称">{{ chartData.name }}</el-descriptions-item>
        <el-descriptions-item label="类别">{{ chartData.category }}</el-descriptions-item>
        <el-descriptions-item label="数据点">{{ chartData.count }}</el-descriptions-item>
      </el-descriptions>
    </el-card>
  </div>
</template>

<style scoped>
.visualization {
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

.stats-card {
  margin-bottom: 20px;
}
</style>
