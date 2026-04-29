<script setup>
import { ref, reactive, onMounted, onBeforeUnmount, nextTick } from 'vue'
import { ElMessage } from 'element-plus'
import * as echarts from 'echarts'
import axios from 'axios'

// 这个页面直接用 axios 调后端；如果要统一错误处理，可改为复用 utils/request。
const API_BASE = 'http://127.0.0.1:8000/api'

// 状态
const loading = ref(false)
const backtestResult = ref(null)
const monteCarloResult = ref(null)

// 配置表单
const backtestForm = reactive({
  symbol: 'USDCNY=X',
  strategy: 'ma_cross',
  days: 756,  // 默认3年回测
  params: {
    short_window: 5,
    long_window: 20,
    period: 14,
    oversold: 30,
    overbought: 70,
    lookback: 10,
    threshold: 0.02
  }
})

const monteCarloForm = reactive({
  symbol: 'USDCNY=X',
  days: 10,  // 预测2周，与AI一致
  historyDays: 2520,  // 历史数据天数（默认10年）
  simulations: 1000,
  threshold: 0.01,  // 阈值1%，过滤小波动
  startDate: '2015-01-01'
})

// 符号选项
const symbolOptions = [
  { value: 'USDCNY=X', label: '美元/人民币' },
  { value: 'GBPUSD=X', label: '英镑/美元' },
  { value: 'EURUSD=X', label: '欧元/美元' },
  { value: 'USDJPY=X', label: '美元/日元' },
  { value: 'AUDUSD=X', label: '澳元/美元' },
  { value: 'DX-Y.NYB', label: '美元指数' },
  { value: 'GC=F', label: '黄金期货' },
  { value: 'CL=F', label: '原油期货' }
]

// 策略选项
const strategyOptions = [
  { value: 'ma_cross', label: '均线交叉', desc: '金叉买入，死叉卖出' },
  { value: 'rsi', label: 'RSI超买超卖', desc: 'RSI超卖买入，超买卖出' },
  { value: 'momentum', label: '动量突破', desc: '突破N日高点买入' }
]

// 图表引用
const equityChartRef = ref(null)
const distributionChartRef = ref(null)
const pathsChartRef = ref(null)
let equityChart = null
let distributionChart = null
let pathsChart = null

// 运行回测
const runBacktest = async () => {
  loading.value = true
  try {
    // 回测接口返回策略权益曲线、交易记录和收益/风险指标。
    const res = await axios.post(`${API_BASE}/backtest/`, {
      symbol: backtestForm.symbol,
      strategy: backtestForm.strategy,
      days: backtestForm.days,
      params: backtestForm.params
    })
    
    if (res.data.success) {
      backtestResult.value = res.data
      await nextTick()
      renderEquityChart(res.data)
      ElMessage.success('回测完成')
    } else {
      ElMessage.error(res.data.error || '回测失败')
    }
  } catch (error) {
    console.error('回测失败:', error)
    ElMessage.error(error.response?.data?.error || '回测失败')
  } finally {
    loading.value = false
  }
}

// 运行蒙特卡洛
const runMonteCarlo = async () => {
  loading.value = true
  try {
    // 蒙特卡洛接口返回未来价格分布、百分位路径和样本路径。
    const res = await axios.post(`${API_BASE}/monte-carlo/`, {
      symbol: monteCarloForm.symbol,
      days: monteCarloForm.days,
      history_days: monteCarloForm.historyDays,
      simulations: monteCarloForm.simulations,
      threshold: monteCarloForm.threshold,
      start_date: monteCarloForm.startDate
    })
    
    if (res.data.success) {
      monteCarloResult.value = res.data
      await nextTick()
      renderDistributionChart(res.data)
      renderPathsChart(res.data)
      ElMessage.success('模拟完成')
    } else {
      ElMessage.error(res.data.error || '模拟失败')
    }
  } catch (error) {
    console.error('模拟失败:', error)
    ElMessage.error(error.response?.data?.error || '模拟失败')
  } finally {
    loading.value = false
  }
}

// 渲染权益曲线
const renderEquityChart = (data) => {
  if (!equityChartRef.value) return
  
  if (!equityChart) {
    equityChart = echarts.init(equityChartRef.value)
  }
  
  // 格式化日期为简短格式 M/D
  // equity_curve 是后端按日期生成的策略净值变化。
  const dates = data.equity_curve.map(e => {
    const d = new Date(e.date)
    return `${d.getMonth() + 1}/${d.getDate()}`
  })
  const equity = data.equity_curve.map(e => e.equity)
  const prices = data.equity_curve.map(e => e.price)
  
  // 标准化价格到与权益相同的起始点
  const priceScale = equity[0] / prices[0]
  const normalizedPrices = prices.map(p => p * priceScale)
  
  // 计算合适的标签间隔
  const labelInterval = Math.max(0, Math.floor(dates.length / 12) - 1)
  
  const option = {
    backgroundColor: 'transparent',
    title: {
      text: '策略收益 vs 持有收益',
      textStyle: { color: '#e2e8f0', fontSize: 14 },
      left: 'center'
    },
    tooltip: {
      trigger: 'axis',
      confine: true,
      formatter: (params) => {
        let result = `${params[0].axisValue}<br/>`
        params.forEach(p => {
          const value = p.seriesName === '策略权益' ? 
            `¥${p.value.toFixed(2)}` : p.value.toFixed(4)
          result += `${p.marker} ${p.seriesName}: ${value}<br/>`
        })
        return result
      }
    },
    legend: {
      data: ['策略权益', '持有收益'],
      textStyle: { color: '#94a3b8', fontSize: 12 },
      top: 30,
      right: 10
    },
    grid: { left: '8%', right: '5%', bottom: '18%', top: '18%' },
    xAxis: {
      type: 'category',
      data: dates,
      axisLine: { lineStyle: { color: '#475569' } },
      axisLabel: { 
        color: '#94a3b8', 
        rotate: 45,
        interval: labelInterval,
        fontSize: 11
      }
    },
    yAxis: [
      {
        type: 'value',
        name: '权益',
        axisLine: { lineStyle: { color: '#475569' } },
        axisLabel: { color: '#94a3b8' },
        splitLine: { lineStyle: { color: '#334155' } }
      }
    ],
    series: [
      {
        name: '策略权益',
        type: 'line',
        data: equity,
        smooth: true,
        lineStyle: { color: '#22c55e', width: 2 },
        itemStyle: { color: '#22c55e' },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(34, 197, 94, 0.3)' },
            { offset: 1, color: 'rgba(34, 197, 94, 0)' }
          ])
        }
      },
      {
        name: '持有收益',
        type: 'line',
        data: normalizedPrices,
        smooth: true,
        lineStyle: { color: '#94a3b8', width: 1, type: 'dashed' },
        itemStyle: { color: '#94a3b8' }
      }
    ]
  }
  
  // 添加交易标记
  // 买卖点标记叠加在图表上，方便看策略什么时候进出场。
  const buyMarks = data.trades.filter(t => t.type === 'BUY').map(t => ({
    name: '买入',
    coord: [t.date, equity[dates.indexOf(t.date)] || t.price * priceScale],
    symbol: 'triangle',
    symbolSize: 12,
    itemStyle: { color: '#ef4444' }
  }))
  
  const sellMarks = data.trades.filter(t => t.type === 'SELL').map(t => ({
    name: '卖出',
    coord: [t.date, equity[dates.indexOf(t.date)] || t.price * priceScale],
    symbol: 'pin',
    symbolSize: 12,
    itemStyle: { color: '#22c55e' }
  }))
  
  option.series[0].markPoint = {
    data: [...buyMarks, ...sellMarks]
  }
  
  equityChart.setOption(option)
}

// 渲染概率分布图
const renderDistributionChart = (data) => {
  if (!distributionChartRef.value) return
  
  if (!distributionChart) {
    distributionChart = echarts.init(distributionChartRef.value)
  }
  
  // final_distribution 是模拟结束日价格的概率密度分布。
  const { bins, density } = data.final_distribution
  const currentPrice = data.current_price
  
  const option = {
    backgroundColor: 'transparent',
    title: {
      text: `${data.days}天后价格分布`,
      textStyle: { color: '#e2e8f0', fontSize: 14 }
    },
    tooltip: {
      trigger: 'axis',
      confine: true,
      formatter: (params) => {
        const price = params[0].axisValue
        const prob = (params[0].value * 100).toFixed(2)
        return `价格: ${parseFloat(price).toFixed(4)}<br/>概率密度: ${prob}%`
      }
    },
    grid: { left: '10%', right: '5%', bottom: '15%' },
    xAxis: {
      type: 'category',
      data: bins.map(b => b.toFixed(4)),
      axisLine: { lineStyle: { color: '#475569' } },
      axisLabel: { 
        color: '#94a3b8', 
        rotate: 45,
        formatter: (v) => parseFloat(v).toFixed(3)
      }
    },
    yAxis: {
      type: 'value',
      name: '概率密度',
      axisLine: { lineStyle: { color: '#475569' } },
      axisLabel: { color: '#94a3b8' },
      splitLine: { lineStyle: { color: '#334155' } }
    },
    series: [{
      type: 'bar',
      data: density,
      itemStyle: {
        color: (params) => {
          const price = bins[params.dataIndex]
          return price >= currentPrice ? '#ef4444' : '#22c55e'
        }
      },
      barWidth: '90%',
      // 当前价格标线
      markLine: {
        silent: true,
        data: [{
          xAxis: bins.findIndex(b => b >= currentPrice),
          lineStyle: { color: '#fbbf24', type: 'dashed', width: 2 },
          label: { formatter: '当前价格', color: '#fbbf24' }
        }]
      }
    }]
  }
  
  distributionChart.setOption(option)
}

// 渲染模拟路径图
const renderPathsChart = (data) => {
  if (!pathsChartRef.value) return
  
  if (!pathsChart) {
    pathsChart = echarts.init(pathsChartRef.value)
  }
  
  // 百分位路径展示“多数情况下价格可能落在哪个范围”。
  const days = Array.from({ length: data.days + 1 }, (_, i) => `Day ${i}`)
  const { percentiles, sample_paths } = data
  
  const option = {
    backgroundColor: 'transparent',
    title: {
      text: '蒙特卡洛模拟路径',
      textStyle: { color: '#e2e8f0', fontSize: 14 }
    },
    tooltip: {
      trigger: 'axis',
      confine: true
    },
    legend: {
      data: ['5%', '25%', '中位数', '75%', '95%'],
      textStyle: { color: '#94a3b8' },
      top: 30
    },
    grid: { left: '10%', right: '5%', bottom: '10%', top: '80' },
    xAxis: {
      type: 'category',
      data: days,
      axisLine: { lineStyle: { color: '#475569' } },
      axisLabel: { color: '#94a3b8' }
    },
    yAxis: {
      type: 'value',
      axisLine: { lineStyle: { color: '#475569' } },
      axisLabel: { color: '#94a3b8' },
      splitLine: { lineStyle: { color: '#334155' } }
    },
    series: [
      // 示例路径（淡色背景）
      ...sample_paths.slice(0, 30).map((path, idx) => ({
        type: 'line',
        data: path,
        smooth: true,
        showSymbol: false,
        lineStyle: { color: 'rgba(148, 163, 184, 0.1)', width: 1 },
        silent: true
      })),
      // 百分位区间
      {
        name: '5%',
        type: 'line',
        data: percentiles.p5,
        smooth: true,
        showSymbol: false,
        lineStyle: { color: '#ef4444', width: 2, type: 'dashed' }
      },
      {
        name: '25%',
        type: 'line',
        data: percentiles.p25,
        smooth: true,
        showSymbol: false,
        lineStyle: { color: '#f59e0b', width: 1 }
      },
      {
        name: '中位数',
        type: 'line',
        data: percentiles.p50,
        smooth: true,
        showSymbol: false,
        lineStyle: { color: '#3b82f6', width: 3 }
      },
      {
        name: '75%',
        type: 'line',
        data: percentiles.p75,
        smooth: true,
        showSymbol: false,
        lineStyle: { color: '#f59e0b', width: 1 }
      },
      {
        name: '95%',
        type: 'line',
        data: percentiles.p95,
        smooth: true,
        showSymbol: false,
        lineStyle: { color: '#22c55e', width: 2, type: 'dashed' }
      }
    ]
  }
  
  pathsChart.setOption(option)
}

// 格式化日期（包含年份）
const formatDate = (dateStr) => {
  if (!dateStr) return ''
  const date = new Date(dateStr)
  const year = date.getFullYear()
  const month = date.getMonth() + 1
  const day = date.getDate()
  return `${year}/${month}/${day}`
}

// 格式化数字
const formatNumber = (num) => {
  if (num >= 1000000) return (num / 1000000).toFixed(2) + 'M'
  if (num >= 1000) return (num / 1000).toFixed(2) + 'K'
  return num.toFixed(2)
}

// 窗口大小调整
const handleResize = () => {
  equityChart?.resize()
  distributionChart?.resize()
  pathsChart?.resize()
}

onMounted(() => {
  window.addEventListener('resize', handleResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  equityChart?.dispose()
  distributionChart?.dispose()
  pathsChart?.dispose()
})
</script>

<template>
  <div class="backtest-container">
    <!-- 页面标题 -->
    <div class="page-header">
      <div class="header-content">
        <div class="title-section">
          <h1 class="page-title">
            <span class="title-icon">📈</span>
            策略回测 & 蒙特卡洛模拟
          </h1>
          <p class="page-subtitle">Strategy Backtest & Monte Carlo Simulation</p>
        </div>
      </div>
    </div>

    <div class="main-content">
      <!-- 左侧配置面板 -->
      <div class="config-panel">
        <!-- 回测配置 -->
        <div class="panel-card">
          <h3 class="panel-title">
            <el-icon><TrendCharts /></el-icon>
            策略回测
          </h3>
          
          <el-form label-position="top" size="small">
            <el-form-item label="交易品种">
              <el-select v-model="backtestForm.symbol" style="width: 100%">
                <el-option
                  v-for="opt in symbolOptions"
                  :key="opt.value"
                  :label="opt.label"
                  :value="opt.value"
                />
              </el-select>
            </el-form-item>

            <el-form-item label="交易策略">
              <el-select v-model="backtestForm.strategy" style="width: 100%">
                <el-option
                  v-for="opt in strategyOptions"
                  :key="opt.value"
                  :label="opt.label"
                  :value="opt.value"
                >
                  <div>
                    <span>{{ opt.label }}</span>
                    <span style="color: #94a3b8; font-size: 12px; margin-left: 8px;">{{ opt.desc }}</span>
                  </div>
                </el-option>
              </el-select>
            </el-form-item>

            <el-form-item label="回测天数">
              <el-slider v-model="backtestForm.days" :min="30" :max="756" show-input />
            </el-form-item>

            <!-- 策略参数 -->
            <template v-if="backtestForm.strategy === 'ma_cross'">
              <el-row :gutter="10">
                <el-col :span="12">
                  <el-form-item label="短期均线">
                    <el-input-number v-model="backtestForm.params.short_window" :min="2" :max="20" style="width: 100%" />
                  </el-form-item>
                </el-col>
                <el-col :span="12">
                  <el-form-item label="长期均线">
                    <el-input-number v-model="backtestForm.params.long_window" :min="10" :max="60" style="width: 100%" />
                  </el-form-item>
                </el-col>
              </el-row>
            </template>

            <template v-if="backtestForm.strategy === 'rsi'">
              <el-form-item label="RSI周期">
                <el-input-number v-model="backtestForm.params.period" :min="5" :max="30" style="width: 100%" />
              </el-form-item>
              <el-row :gutter="10">
                <el-col :span="12">
                  <el-form-item label="超卖线">
                    <el-input-number v-model="backtestForm.params.oversold" :min="10" :max="40" style="width: 100%" />
                  </el-form-item>
                </el-col>
                <el-col :span="12">
                  <el-form-item label="超买线">
                    <el-input-number v-model="backtestForm.params.overbought" :min="60" :max="90" style="width: 100%" />
                  </el-form-item>
                </el-col>
              </el-row>
            </template>

            <template v-if="backtestForm.strategy === 'momentum'">
              <el-form-item label="回望周期">
                <el-input-number v-model="backtestForm.params.lookback" :min="5" :max="30" style="width: 100%" />
              </el-form-item>
            </template>

            <el-button type="primary" @click="runBacktest" :loading="loading" style="width: 100%; margin-top: 10px;">
              <el-icon v-if="!loading"><VideoPlay /></el-icon>
              {{ loading ? '回测中...' : '开始回测' }}
            </el-button>
          </el-form>
        </div>

        <!-- 蒙特卡洛配置 -->
        <div class="panel-card">
          <h3 class="panel-title">
            <el-icon><Histogram /></el-icon>
            蒙特卡洛模拟
          </h3>
          
          <el-form label-position="top" size="small">
            <el-form-item label="预测品种">
              <el-select v-model="monteCarloForm.symbol" style="width: 100%">
                <el-option
                  v-for="opt in symbolOptions"
                  :key="opt.value"
                  :label="opt.label"
                  :value="opt.value"
                />
              </el-select>
            </el-form-item>

            <el-form-item label="预测天数">
              <el-slider v-model="monteCarloForm.days" :min="5" :max="60" show-input />
            </el-form-item>

            <el-form-item label="历史数据">
              <el-select v-model="monteCarloForm.historyDays" style="width: 100%">
                <el-option :value="252" label="1年 (252天)" />
                <el-option :value="504" label="2年 (504天)" />
                <el-option :value="756" label="3年 (756天)" />
                <el-option :value="1260" label="5年 (1260天)" />
                <el-option :value="2520" label="10年 (2520天)" />
              </el-select>
            </el-form-item>

            <el-form-item label="模拟次数">
              <el-select v-model="monteCarloForm.simulations" style="width: 100%">
                <el-option :value="500" label="500次 (快速)" />
                <el-option :value="1000" label="1000次 (标准)" />
                <el-option :value="5000" label="5000次 (精确)" />
              </el-select>
            </el-form-item>

            <el-button type="success" @click="runMonteCarlo" :loading="loading" style="width: 100%; margin-top: 10px;">
              <el-icon v-if="!loading"><Cpu /></el-icon>
              {{ loading ? '模拟中...' : '运行模拟' }}
            </el-button>
          </el-form>
        </div>
      </div>

      <!-- 右侧结果展示 -->
      <div class="result-panel">
        <!-- 回测结果 -->
        <div class="panel-card" v-if="backtestResult">
          <h3 class="panel-title">回测结果</h3>
          
          <!-- 核心指标 -->
          <div class="metrics-grid">
            <div class="metric-card" :class="backtestResult.total_return >= 0 ? 'up' : 'down'">
              <div class="metric-label">总收益率</div>
              <div class="metric-value">{{ backtestResult.total_return }}%</div>
            </div>
            <div class="metric-card">
              <div class="metric-label">最大回撤</div>
              <div class="metric-value warn">-{{ backtestResult.max_drawdown }}%</div>
            </div>
            <div class="metric-card">
              <div class="metric-label">胜率</div>
              <div class="metric-value">{{ backtestResult.win_rate }}%</div>
            </div>
            <div class="metric-card">
              <div class="metric-label">盈亏比</div>
              <div class="metric-value">{{ backtestResult.profit_factor }}</div>
            </div>
            <div class="metric-card">
              <div class="metric-label">夏普比率</div>
              <div class="metric-value">{{ backtestResult.sharpe_ratio }}</div>
            </div>
            <div class="metric-card">
              <div class="metric-label">总交易次数</div>
              <div class="metric-value">{{ backtestResult.total_trades }}</div>
            </div>
          </div>
          
          <!-- 权益曲线 -->
          <div ref="equityChartRef" class="chart-container"></div>
          
          <!-- 交易记录 -->
          <div class="trades-section" v-if="backtestResult.trades.length">
            <h4>最近交易记录 ({{ backtestResult.trades.length }}笔) <span style="font-size: 12px; color: #909399; font-weight: normal;">— 仅展示最近32笔</span></h4>
            <el-table :data="backtestResult.trades.slice(-32)" size="small" max-height="500" stripe>
              <el-table-column prop="date" label="日期" width="120">
                <template #default="{ row }">{{ formatDate(row.date) }}</template>
              </el-table-column>
              <el-table-column prop="type" label="操作" width="70" align="center">
                <template #default="{ row }">
                  <el-tag :type="row.type === 'BUY' ? 'danger' : 'success'" size="small" effect="dark">
                    {{ row.type === 'BUY' ? '买入' : '卖出' }}
                  </el-tag>
                </template>
              </el-table-column>
              <el-table-column prop="price" label="价格" width="90" align="right">
                <template #default="{ row }">{{ row.price.toFixed(4) }}</template>
              </el-table-column>
              <el-table-column prop="pnl" label="盈亏" align="right">
                <template #default="{ row }">
                  <span v-if="row.pnl !== undefined" :class="row.pnl >= 0 ? 'text-up' : 'text-down'">
                    {{ row.pnl >= 0 ? '+' : '' }}{{ row.pnl }}%
                  </span>
                  <span v-else class="text-muted">—</span>
                </template>
              </el-table-column>
            </el-table>
          </div>
        </div>

        <!-- 蒙特卡洛结果 -->
        <div class="panel-card" v-if="monteCarloResult">
          <h3 class="panel-title">蒙特卡洛模拟结果</h3>
          
          <!-- 概率统计 -->
          <div class="prob-cards">
            <div class="prob-card up">
              <div class="prob-icon">📈</div>
              <div class="prob-content">
                <div class="prob-label">上涨概率</div>
                <div class="prob-value">{{ monteCarloResult.probabilities.up }}%</div>
              </div>
            </div>
            <div class="prob-card down">
              <div class="prob-icon">📉</div>
              <div class="prob-content">
                <div class="prob-label">下跌概率</div>
                <div class="prob-value">{{ monteCarloResult.probabilities.down }}%</div>
              </div>
            </div>
            <div class="prob-card">
              <div class="prob-icon">➖</div>
              <div class="prob-content">
                <div class="prob-label">中性概率</div>
                <div class="prob-value">{{ (100 - (monteCarloResult.probabilities.up + monteCarloResult.probabilities.down)).toFixed(1) }}%</div>
              </div>
            </div>
            <div class="prob-card risk">
              <div class="prob-icon">⚠️</div>
              <div class="prob-content">
                <div class="prob-label">VaR (95%)</div>
                <div class="prob-value">{{ monteCarloResult.risk.var_95_pct }}%</div>
              </div>
            </div>
          </div>

          <!-- 阈值说明 -->
          <div v-if="monteCarloResult.probabilities && monteCarloResult.probabilities.threshold !== undefined"
               style="color:#94a3b8;font-size:12px;margin:-6px 0 10px 2px;">
            基于阈值 ±{{ (monteCarloResult.probabilities.threshold * 100).toFixed(1) }}% 统计：
            上/下为超阈值概率；中性 = 100% − (上 + 下)
          </div>

          <!-- 价格预测统计 -->
          <div class="stats-section">
            <div class="stat-item">
              <span class="stat-label">当前价格</span>
              <span class="stat-value">{{ monteCarloResult.current_price.toFixed(4) }}</span>
            </div>
            <div class="stat-item">
              <span class="stat-label">预期均值</span>
              <span class="stat-value">{{ monteCarloResult.statistics.mean.toFixed(4) }}</span>
            </div>
            <div class="stat-item">
              <span class="stat-label">预期中位数</span>
              <span class="stat-value">{{ monteCarloResult.statistics.median.toFixed(4) }}</span>
            </div>
            <div class="stat-item">
              <span class="stat-label">最小~最大</span>
              <span class="stat-value">{{ monteCarloResult.statistics.min.toFixed(4) }} ~ {{ monteCarloResult.statistics.max.toFixed(4) }}</span>
            </div>
          </div>
          
          <!-- 分布图 -->
          <div ref="distributionChartRef" class="chart-container"></div>
          
          <!-- 路径图 -->
          <div ref="pathsChartRef" class="chart-container"></div>
        </div>

        <!-- 空状态 -->
        <div class="empty-state" v-if="!backtestResult && !monteCarloResult">
          <el-empty description="选择策略或模拟参数，开始分析">
            <template #image>
              <div style="font-size: 64px;">🎯</div>
            </template>
          </el-empty>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.backtest-container {
  min-height: calc(100vh - 150px);
  background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%);
  padding: 20px;
  margin: -32px;
  overflow-y: auto;
}

.page-header {
  margin-bottom: 20px;
}

.header-content {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.page-title {
  font-size: 28px;
  font-weight: 700;
  color: #f1f5f9;
  margin: 0;
  display: flex;
  align-items: center;
  gap: 12px;
}

.title-icon {
  font-size: 32px;
}

.page-subtitle {
  color: #64748b;
  margin: 4px 0 0 0;
  font-size: 14px;
}

.main-content {
  display: flex;
  gap: 20px;
}

.config-panel {
  width: 320px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.result-panel {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.panel-card {
  background: rgba(30, 41, 59, 0.8);
  border-radius: 12px;
  padding: 20px;
  border: 1px solid rgba(71, 85, 105, 0.5);
}

.panel-title {
  color: #e2e8f0;
  font-size: 16px;
  font-weight: 600;
  margin: 0 0 16px 0;
  display: flex;
  align-items: center;
  gap: 8px;
}

.metrics-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
  margin-bottom: 20px;
}

.metric-card {
  background: rgba(51, 65, 85, 0.5);
  border-radius: 8px;
  padding: 12px;
  text-align: center;
}

.metric-card.up {
  border-left: 3px solid #ef4444;
}

.metric-card.down {
  border-left: 3px solid #22c55e;
}

.metric-label {
  color: #94a3b8;
  font-size: 12px;
  margin-bottom: 4px;
}

.metric-value {
  color: #f1f5f9;
  font-size: 20px;
  font-weight: 700;
}

.metric-value.warn {
  color: #f59e0b;
}

.chart-container {
  width: 100%;
  height: 300px;
  min-height: 300px;
  margin-top: 16px;
  background: rgba(15, 23, 42, 0.5);
  border-radius: 8px;
}

.prob-cards {
  display: flex;
  gap: 12px;
  margin-bottom: 16px;
}

.prob-card {
  flex: 1;
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 16px;
  border-radius: 10px;
  background: rgba(51, 65, 85, 0.5);
}

.prob-card.up {
  border: 1px solid rgba(239, 68, 68, 0.3);
  background: rgba(239, 68, 68, 0.1);
}

.prob-card.down {
  border: 1px solid rgba(34, 197, 94, 0.3);
  background: rgba(34, 197, 94, 0.1);
}

.prob-card.risk {
  border: 1px solid rgba(245, 158, 11, 0.3);
  background: rgba(245, 158, 11, 0.1);
}

.prob-icon {
  font-size: 32px;
}

.prob-label {
  color: #94a3b8;
  font-size: 12px;
}

.prob-value {
  color: #f1f5f9;
  font-size: 24px;
  font-weight: 700;
}

.stats-section {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 8px;
  margin-bottom: 16px;
}

.stat-item {
  display: flex;
  justify-content: space-between;
  padding: 8px 12px;
  background: rgba(51, 65, 85, 0.3);
  border-radius: 6px;
}

.stat-label {
  color: #94a3b8;
  font-size: 13px;
}

.stat-value {
  color: #e2e8f0;
  font-size: 13px;
  font-weight: 500;
}

.trades-section h4 {
  color: #e2e8f0;
  font-size: 14px;
  font-weight: 600;
  margin: 20px 0 12px 0;
  padding-bottom: 8px;
  border-bottom: 1px solid rgba(71, 85, 105, 0.5);
}

.text-up {
  color: #ef4444;
  font-weight: 600;
}

.text-down {
  color: #22c55e;
  font-weight: 600;
}

.text-muted {
  color: #64748b;
}

.empty-state {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 400px;
  background: rgba(30, 41, 59, 0.5);
  border-radius: 12px;
  border: 1px dashed rgba(71, 85, 105, 0.5);
}

:deep(.el-form-item__label) {
  color: #94a3b8;
}

:deep(.el-input__inner),
:deep(.el-select .el-input__inner),
:deep(.el-input-number) {
  background: rgba(51, 65, 85, 0.5);
  border-color: #475569;
  color: #e2e8f0;
}

:deep(.el-slider__runway) {
  background: #334155;
}

:deep(.el-slider__bar) {
  background: #3b82f6;
}

:deep(.el-table) {
  --el-table-bg-color: transparent;
  --el-table-tr-bg-color: transparent;
  --el-table-header-bg-color: rgba(51, 65, 85, 0.6);
  --el-table-row-hover-bg-color: rgba(59, 130, 246, 0.15);
  --el-table-border-color: rgba(71, 85, 105, 0.4);
  --el-table-text-color: #e2e8f0;
  --el-table-header-text-color: #94a3b8;
  font-size: 13px;
}

:deep(.el-table--striped .el-table__body tr.el-table__row--striped td.el-table__cell) {
  background: rgba(51, 65, 85, 0.25);
}

:deep(.el-table th.el-table__cell) {
  font-weight: 600;
  font-size: 12px;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}
</style>
