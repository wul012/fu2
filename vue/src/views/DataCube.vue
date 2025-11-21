<script setup>
import { ref, onMounted, computed, watch } from 'vue'
import { ElMessage } from 'element-plus'
import * as echarts from 'echarts'
import 'echarts-gl' // ECharts GL会自动注册到echarts
import axios from 'axios'

const API_BASE = 'http://127.0.0.1:8000/api'

// 状态管理
const loading = ref(true)
const chartRef = ref(null)
let chart = null

// 数据
const cubeData = ref({
  dates: [],
  symbols: [],
  data: []
})

// 控制面板
const controls = ref({
  days: 30,
  playSpeed: 500,  // 增加到500ms，减少对旋转的影响
  viewAngle: 30,
  autoRotate: false,
  showGrid: true,
  colorScheme: 'gradient',
  chartType: 'scatter3D' // scatter3D, surface, line3D
})

// 货币对筛选
const selectedSymbols = ref([])
const allSymbols = computed(() => cubeData.value.symbols.map(s => s.symbol))

// AI助手
const aiInsights = ref([])
const showAiPanel = ref(false)
const aiAnalyzing = ref(false)

// 实时统计数据
const currentStats = computed(() => {
  if (!cubeData.value.data.length || currentTimeIndex.value < 0) {
    return { avgChange: 0, maxGain: 0, maxLoss: 0, volatility: 0 }
  }
  
  const changes = cubeData.value.data.map(symbolData => {
    if (symbolData[currentTimeIndex.value]) {
      return symbolData[currentTimeIndex.value].change_pct || 0
    }
    return 0
  }).filter(c => c !== 0)
  
  if (changes.length === 0) return { avgChange: 0, maxGain: 0, maxLoss: 0, volatility: 0 }
  
  const avgChange = changes.reduce((a, b) => a + b, 0) / changes.length
  const maxGain = Math.max(...changes)
  const maxLoss = Math.min(...changes)
  const volatility = Math.sqrt(changes.reduce((sum, c) => sum + Math.pow(c - avgChange, 2), 0) / changes.length)
  
  return {
    avgChange: avgChange.toFixed(2),
    maxGain: maxGain.toFixed(2),
    maxLoss: maxLoss.toFixed(2),
    volatility: volatility.toFixed(2)
  }
})

// 筛选后的数据
const filteredData = computed(() => {
  if (selectedSymbols.value.length === 0) {
    return cubeData.value
  }
  
  const filteredIndices = cubeData.value.symbols
    .map((s, idx) => selectedSymbols.value.includes(s.symbol) ? idx : -1)
    .filter(idx => idx !== -1)
  
  return {
    dates: cubeData.value.dates,
    symbols: cubeData.value.symbols.filter((s, idx) => filteredIndices.includes(idx)),
    data: cubeData.value.data.filter((d, idx) => filteredIndices.includes(idx))
  }
})

// 时间轴播放
const isPlaying = ref(false)
const currentTimeIndex = ref(0)
let playInterval = null

// 计算属性
const maxTimeIndex = computed(() => cubeData.value.dates.length - 1)
const currentDate = computed(() => cubeData.value.dates[currentTimeIndex.value] || '')

// 加载数据
const loadData = async () => {
  loading.value = true
  try {
    const res = await axios.get(`${API_BASE}/cube/3d-data/`, {
      params: {
        days: controls.value.days,
        symbols: selectedSymbols.value.length > 0 ? selectedSymbols.value.join(',') : undefined
      }
    })
    cubeData.value = res.data
    currentTimeIndex.value = 0
    
    // 初始化选择（全选）
    if (selectedSymbols.value.length === 0) {
      selectedSymbols.value = res.data.symbols.map(s => s.symbol)
    }
    
    renderChart()
    ElMessage.success(`成功加载 ${res.data.symbols.length} 个货币对，${res.data.dates.length} 天数据`)
    
    // 自动触发AI分析
    analyzeData()
  } catch (error) {
    console.error('加载数据失败:', error)
    ElMessage.error(error.response?.data?.error || '数据加载失败，请稍后重试')
  } finally {
    loading.value = false
  }
}

// AI智能分析函数
const analyzeData = () => {
  if (!cubeData.value.data.length || !cubeData.value.symbols.length) {
    return
  }
  
  aiAnalyzing.value = true
  aiInsights.value = []
  
  setTimeout(() => {
    const insights = []
    
    // 1. 整体趋势分析
    const allChanges = cubeData.value.data.flatMap(symbolData => 
      symbolData.map(d => d?.change_pct || 0).filter(c => c !== 0)
    )
    const avgChange = allChanges.reduce((a, b) => a + b, 0) / allChanges.length
    const trend = avgChange > 0.5 ? '📈 整体上涨' : avgChange < -0.5 ? '📉 整体下跌' : '➡️ 横盘整理'
    insights.push({
      type: 'trend',
      icon: avgChange > 0 ? '📈' : '📉',
      title: '市场趋势',
      content: `${trend}，平均涨跌幅 ${avgChange.toFixed(2)}%`,
      importance: 'high'
    })
    
    // 2. 识别最强/最弱资产
    const symbolPerformance = cubeData.value.symbols.map((symbol, idx) => {
      const changes = cubeData.value.data[idx].map(d => d?.change_pct || 0).filter(c => c !== 0)
      const avg = changes.reduce((a, b) => a + b, 0) / changes.length
      return { symbol: symbol.name, avg }
    })
    const best = symbolPerformance.reduce((a, b) => a.avg > b.avg ? a : b)
    const worst = symbolPerformance.reduce((a, b) => a.avg < b.avg ? a : b)
    insights.push({
      type: 'performance',
      icon: '🏆',
      title: '表现最佳',
      content: `${best.symbol} 平均涨幅 ${best.avg.toFixed(2)}%`,
      importance: 'medium'
    })
    insights.push({
      type: 'performance',
      icon: '⚠️',
      title: '表现最弱',
      content: `${worst.symbol} 平均跌幅 ${worst.avg.toFixed(2)}%`,
      importance: 'medium'
    })
    
    // 3. 波动性分析
    const volatility = Math.sqrt(allChanges.reduce((sum, c) => sum + Math.pow(c - avgChange, 2), 0) / allChanges.length)
    const volLevel = volatility > 2 ? '高波动' : volatility > 1 ? '中等波动' : '低波动'
    insights.push({
      type: 'volatility',
      icon: volatility > 2 ? '⚡' : '📊',
      title: '市场波动',
      content: `当前${volLevel}，波动率 ${volatility.toFixed(2)}%`,
      importance: volatility > 2 ? 'high' : 'low'
    })
    
    // 4. 异常检测
    const extremeChanges = allChanges.filter(c => Math.abs(c) > 3)
    if (extremeChanges.length > 0) {
      insights.push({
        type: 'anomaly',
        icon: '🔴',
        title: '异常波动',
        content: `检测到 ${extremeChanges.length} 个极端波动点（>3%）`,
        importance: 'high'
      })
    }
    
    // 5. 相关性提示
    const positiveCount = allChanges.filter(c => c > 0).length
    const correlationLevel = positiveCount / allChanges.length
    if (correlationLevel > 0.7) {
      insights.push({
        type: 'correlation',
        icon: '🔗',
        title: '高度相关',
        content: `${(correlationLevel * 100).toFixed(0)}% 的资产同向波动`,
        importance: 'medium'
      })
    }
    
    // 6. 智能建议
    if (avgChange > 1 && volatility < 1.5) {
      insights.push({
        type: 'recommendation',
        icon: '💡',
        title: 'AI建议',
        content: '稳健上涨趋势，低波动环境，可考虑持有',
        importance: 'high'
      })
    } else if (avgChange < -1 && volatility > 2) {
      insights.push({
        type: 'recommendation',
        icon: '💡',
        title: 'AI建议',
        content: '下跌+高波动，建议谨慎操作，注意风险',
        importance: 'high'
      })
    }
    
    aiInsights.value = insights
    aiAnalyzing.value = false
  }, 1000) // 模拟AI计算时间
}

// 导出3D视图截图
const export3DView = () => {
  if (!chart) {
    ElMessage.warning('请先加载数据')
    return
  }
  
  const url = chart.getDataURL({
    type: 'png',
    pixelRatio: 2,
    backgroundColor: '#0f172a'
  })
  
  const link = document.createElement('a')
  link.download = `3d-cube-${new Date().getTime()}.png`
  link.href = url
  link.click()
  
  ElMessage.success('3D视图已导出')
}

// 导出当前数据为CSV
const exportCurrentData = () => {
  if (!cubeData.value.dates.length) {
    ElMessage.warning('暂无数据可导出')
    return
  }
  
  let csv = 'Date,' + filteredData.value.symbols.map(s => s.symbol).join(',') + '\n'
  
  filteredData.value.dates.forEach((date, dateIdx) => {
    const row = [date]
    filteredData.value.data.forEach(symbolData => {
      row.push(symbolData[dateIdx]?.value || '')
    })
    csv += row.join(',') + '\n'
  })
  
  const blob = new Blob([csv], { type: 'text/csv' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.download = `cube-data-${new Date().getTime()}.csv`
  link.href = url
  link.click()
  URL.revokeObjectURL(url)
  
  ElMessage.success('数据已导出为CSV文件')
}

// 渲染3D图表
const renderChart = () => {
  if (!chart && chartRef.value) {
    chart = echarts.init(chartRef.value)
  }
  
  if (!chart) return
  
  const data = []
  const surfaceData = [] // 曲面图数据
  const { dates, symbols, data: rawData } = filteredData.value
  
  if (!dates.length || !symbols.length) {
    chart.clear()
    return
  }
  
  // 准备3D数据点 - 始终显示所有数据
  symbols.forEach((symbol, symbolIdx) => {
    dates.forEach((date, dateIdx) => {
      if (rawData[symbolIdx] && rawData[symbolIdx][dateIdx]) {
        const point = rawData[symbolIdx][dateIdx]
        // 判断是否是当前高亮的时间点
        const isCurrentTime = isPlaying.value && dateIdx === currentTimeIndex.value
        // 判断是否是未来的数据点（在播放时变暗）
        const isFuture = isPlaying.value && dateIdx > currentTimeIndex.value
        
        data.push({
          value: [dateIdx, symbolIdx, point.value],
          changePct: point.change_pct,
          symbol: symbol.symbol,
          name: symbol.name,
          date: date,
          isCurrentTime: isCurrentTime,
          isFuture: isFuture
        })
        // 为曲面图准备数据
        surfaceData.push([dateIdx, symbolIdx, point.value])
      } else {
        surfaceData.push([dateIdx, symbolIdx, 0])
      }
    })
  })
  
  // 配色方案
  const getColor = (changePct) => {
    if (controls.value.colorScheme === 'gradient') {
      // 红绿渐变：跌-绿，涨-红
      if (changePct > 0) {
        const intensity = Math.min(changePct / 5, 1) // 5%为最红
        return `rgba(239, 68, 68, ${0.5 + intensity * 0.5})`
      } else {
        const intensity = Math.min(Math.abs(changePct) / 5, 1)
        return `rgba(34, 197, 94, ${0.5 + intensity * 0.5})`
      }
    } else if (controls.value.colorScheme === 'heatmap') {
      // 热力图配色
      const normalized = (changePct + 10) / 20 // 归一化到0-1
      return echarts.color.lerp(normalized, ['#313695', '#4575b4', '#74add1', '#abd9e9', 
                                               '#e0f3f8', '#ffffbf', '#fee090', '#fdae61', 
                                               '#f46d43', '#d73027', '#a50026'])
    }
    return '#667eea'
  }
  
  const chartData = data.map(d => {
    // 计算透明度：未来数据几乎透明，当前点完全不透明，历史点正常透明度
    const baseColor = getColor(d.changePct)
    let opacity = 0.8  // 默认透明度
    if (d.isFuture) {
      opacity = 0.05  // 未来数据几乎不可见
    } else if (d.isCurrentTime) {
      opacity = 1  // 当前时间点完全不透明
    } else if (isPlaying.value) {
      opacity = 0.6  // 播放时历史数据稍微暗一些
    }
    
    return {
      value: d.value,
      itemStyle: {
        color: baseColor,
        opacity: opacity,
        borderWidth: d.isCurrentTime ? 2 : 0,
        borderColor: d.isCurrentTime ? '#fbbf24' : 'transparent'
      },
      label: {
        show: d.isCurrentTime,
        formatter: '{c}',
        fontSize: 10,
        color: '#fbbf24'
      },
      emphasis: {
        itemStyle: {
          color: '#fbbf24',
          opacity: 1
        }
      },
      tooltip: {
        formatter: () => {
          return `
            <div style="font-weight: bold; margin-bottom: 8px;">${d.name}</div>
            <div>日期: ${d.date}</div>
            <div>价格: ${d.value[2].toFixed(4)}</div>
            <div style="color: ${d.changePct >= 0 ? '#ef4444' : '#22c55e'}">
              涨跌: ${d.changePct >= 0 ? '+' : ''}${d.changePct}%
            </div>
          `
        }
      }
    }
  })
  
  const option = {
    backgroundColor: '#0f172a',
    tooltip: {
      backgroundColor: 'rgba(15, 23, 42, 0.95)',
      borderColor: '#475569',
      textStyle: {
        color: '#f1f5f9'
      }
    },
    visualMap: {
      show: false,
      dimension: 2,
      min: 0,
      max: 100,
      inRange: {
        color: ['#313695', '#4575b4', '#74add1', '#abd9e9', '#e0f3f8', 
                '#ffffbf', '#fee090', '#fdae61', '#f46d43', '#d73027', '#a50026']
      }
    },
    grid3D: {
      boxWidth: 200,
      boxHeight: 100,
      boxDepth: 100,
      viewControl: {
        alpha: controls.value.viewAngle,
        beta: 30,
        autoRotate: controls.value.autoRotate,
        autoRotateSpeed: 5,
        distance: 250
      },
      light: {
        main: {
          intensity: 1.2,
          shadow: true
        },
        ambient: {
          intensity: 0.3
        }
      },
      environment: 'auto',
      show: controls.value.showGrid,
      splitLine: {
        lineStyle: {
          color: '#334155',
          width: 1
        }
      },
      axisPointer: {
        show: true,
        lineStyle: {
          color: '#667eea',
          width: 2
        }
      }
    },
    xAxis3D: {
      type: 'value',
      name: '时间',
      nameTextStyle: {
        color: '#94a3b8',
        fontSize: 14
      },
      axisLabel: {
        formatter: (val) => {
          const idx = Math.floor(val)
          return dates[idx] ? dates[idx].substring(5) : ''
        },
        textStyle: {
          color: '#94a3b8',
          fontSize: 10
        }
      },
      splitLine: {
        lineStyle: {
          color: '#64748b',
          width: 2,
          opacity: 0.8
        }
      },
      axisLine: {
        lineStyle: {
          color: '#94a3b8',
          width: 2.5
        }
      }
    },
    yAxis3D: {
      type: 'value',
      name: '货币对',
      nameTextStyle: {
        color: '#94a3b8',
        fontSize: 14
      },
      axisLabel: {
        formatter: (val) => {
          const idx = Math.floor(val)
          return symbols[idx] ? symbols[idx].symbol.split('=')[0].substring(0, 6) : ''
        },
        textStyle: {
          color: '#94a3b8',
          fontSize: 10
        }
      },
      splitLine: {
        lineStyle: {
          color: '#64748b',
          width: 2,
          opacity: 0.8
        }
      },
      axisLine: {
        lineStyle: {
          color: '#94a3b8',
          width: 2.5
        }
      }
    },
    zAxis3D: {
      type: 'value',
      name: '价格',
      nameTextStyle: {
        color: '#94a3b8',
        fontSize: 14
      },
      axisLabel: {
        textStyle: {
          color: '#94a3b8',
          fontSize: 10
        }
      },
      splitLine: {
        lineStyle: {
          color: '#64748b',
          width: 2,
          opacity: 0.8
        }
      },
      axisLine: {
        lineStyle: {
          color: '#94a3b8',
          width: 2.5
        }
      }
    },
    series: [
      {
        type: controls.value.chartType,
        data: controls.value.chartType === 'surface' ? surfaceData : chartData,
        ...(controls.value.chartType === 'surface' && {
          // 曲面图特殊配置
          dataShape: [dates.length, symbols.length],
          wireframe: {
            show: false
          },
          shading: 'lambert',
          itemStyle: {
            opacity: 0.9
          }
        }),
        ...( controls.value.chartType !== 'surface' && {
          // 散点图和柱状图配置
          shading: 'lambert',
          label: {
            show: false
          },
          emphasis: {
            label: {
              show: false
            },
            itemStyle: {
              color: '#fbbf24',
              borderWidth: 2,
              borderColor: '#fff'
            }
          },
          itemStyle: {
            opacity: 0.8
          }
        })
      }
    ]
  }
  
  // 播放时的特殊处理：只更新series，不触及任何其他配置
  if (isPlaying.value) {
    // 播放时只设置series，禁用动画加快更新速度
    chart.setOption(
      {
        animation: false,  // 禁用动画
        series: option.series
      },
      {
        replaceMerge: ['series'],
        notMerge: false
      }
    )
  } else {
    // 非播放状态，正常设置完整配置
    const existingOption = chart ? chart.getOption() : null
    
    if (existingOption && existingOption.series && existingOption.series.length > 0) {
      // Chart已有数据，使用replaceMerge
      chart.setOption(
        {
          series: option.series
        },
        {
          replaceMerge: ['series']
        }
      )
    } else {
      // 首次渲染，设置完整配置
      chart.setOption(option, true)
    }
  }
}

// 时间轴控制
// 帧计数器，用于跳帧渲染
let frameCounter = 0

const playTimeline = () => {
  if (isPlaying.value) {
    pauseTimeline()
    return
  }
  
  isPlaying.value = true
  frameCounter = 0
  
  playInterval = setInterval(() => {
    if (currentTimeIndex.value >= maxTimeIndex.value) {
      currentTimeIndex.value = 0
      frameCounter = 0
    } else {
      currentTimeIndex.value++
      frameCounter++
    }
    
    // 每3帧才更新一次图表，减少对旋转的影响
    if (frameCounter % 3 === 0) {
      highlightCurrentTime()
    }
  }, controls.value.playSpeed)
}

const pauseTimeline = () => {
  isPlaying.value = false
  if (playInterval) {
    clearInterval(playInterval)
    playInterval = null
  }
  // 暂停后强制完整渲染，应用用户的控制设置
  if (chart) {
    chart.clear()  // 清空chart，强制下次renderChart使用完整配置
  }
  renderChart()
}

const resetTimeline = () => {
  pauseTimeline()
  currentTimeIndex.value = 0
  highlightCurrentTime()
}

const highlightCurrentTime = () => {
  // 播放和非播放状态都需要更新图表
  if (chart) {
    renderChart()
  }
}

// 监听控制变化 - 需要完整渲染以应用设置
const forceFullRender = () => {
  if (chart && !isPlaying.value) {  // 非播放状态时才强制完整渲染
    chart.clear()
  }
  renderChart()
}

watch(() => controls.value.chartType, forceFullRender)
watch(() => controls.value.showGrid, forceFullRender)
watch(() => controls.value.colorScheme, forceFullRender)
watch(() => controls.value.viewAngle, forceFullRender)
watch(() => controls.value.autoRotate, forceFullRender)
watch(() => selectedSymbols.value, forceFullRender, { deep: true })

// 生命周期
onMounted(() => {
  loadData()
  
  // 响应式调整
  window.addEventListener('resize', () => {
    if (chart) {
      chart.resize()
    }
  })
})
</script>

<template>
  <div class="data-cube-container">
    <!-- 顶部标题栏 -->
    <div class="cube-header">
      <div class="header-content">
        <div class="title-section">
          <h1 class="page-title">
            <el-icon class="title-icon"><Box /></el-icon>
            数据探索魔方
          </h1>
          <p class="page-subtitle">3D交互式数据可视化系统</p>
        </div>
        <div class="header-actions">
          <el-button @click="export3DView" :disabled="loading">
            <el-icon><Camera /></el-icon>
            导出视图
          </el-button>
          <el-button @click="exportCurrentData" :disabled="loading">
            <el-icon><Download /></el-icon>
            导出数据
          </el-button>
          <el-button type="primary" @click="loadData" :loading="loading">
            <el-icon><Refresh /></el-icon>
            刷新数据
          </el-button>
        </div>
      </div>
    </div>

    <!-- 主内容区 -->
    <div class="cube-content">
      <!-- 左侧控制面板 -->
      <div class="control-panel">
        <div class="panel-section">
          <h3 class="section-title">数据范围</h3>
          <el-form label-position="top" size="large">
            <el-form-item label="时间跨度（天）">
              <el-input-number v-model="controls.days" :min="7" :max="90" :step="7" />
            </el-form-item>
          </el-form>
        </div>

        <el-divider />

        <div class="panel-section">
          <h3 class="section-title">
            货币对筛选
            <el-tooltip content="选择要显示的货币对" placement="top">
              <el-icon style="margin-left: 4px; font-size: 14px;"><QuestionFilled /></el-icon>
            </el-tooltip>
          </h3>
          <el-select 
            v-model="selectedSymbols" 
            multiple 
            placeholder="选择货币对"
            collapse-tags
            collapse-tags-tooltip
            style="width: 100%"
            size="large"
          >
            <el-option 
              v-for="symbol in allSymbols" 
              :key="symbol" 
              :label="symbol" 
              :value="symbol"
            />
          </el-select>
          <div class="filter-actions">
            <el-button size="small" @click="selectedSymbols = allSymbols" text>全选</el-button>
            <el-button size="small" @click="selectedSymbols = []" text>清空</el-button>
          </div>
        </div>

        <el-divider />

        <div class="panel-section">
          <h3 class="section-title">图表类型</h3>
          <el-radio-group v-model="controls.chartType" size="large">
            <el-radio label="scatter3D">散点图</el-radio>
            <el-radio label="bar3D">柱状图</el-radio>
            <el-radio label="surface">曲面图</el-radio>
          </el-radio-group>
        </div>

        <el-divider />

        <div class="panel-section">
          <h3 class="section-title">配色方案</h3>
          <el-radio-group v-model="controls.colorScheme" size="large">
            <el-radio label="gradient">涨跌渐变</el-radio>
            <el-radio label="heatmap">热力图</el-radio>
          </el-radio-group>
        </div>

        <el-divider />

        <div class="panel-section">
          <h3 class="section-title">视图控制</h3>
          <el-form label-position="top" size="large">
            <el-form-item label="视角角度">
              <el-slider v-model="controls.viewAngle" :min="0" :max="90" />
            </el-form-item>
            <el-form-item>
              <el-switch v-model="controls.autoRotate" active-text="自动旋转" />
            </el-form-item>
            <el-form-item>
              <el-switch v-model="controls.showGrid" active-text="显示网格" />
            </el-form-item>
          </el-form>
        </div>

        <el-divider />

        <div class="panel-section">
          <h3 class="section-title">时间轴动画</h3>
          <el-form label-position="top" size="large">
            <el-form-item label="播放速度（ms）">
              <el-input-number v-model="controls.playSpeed" :min="50" :max="1000" :step="50" />
            </el-form-item>
          </el-form>
          <div class="timeline-controls">
            <el-button @click="playTimeline" :type="isPlaying ? 'warning' : 'success'">
              <el-icon v-if="!isPlaying"><VideoPlay /></el-icon>
              <el-icon v-else><VideoPause /></el-icon>
              {{ isPlaying ? '暂停' : '播放' }}
            </el-button>
            <el-button @click="resetTimeline">
              <el-icon><Refresh /></el-icon>
              重置
            </el-button>
          </div>
        </div>
      </div>

      <!-- 右侧图表区域 -->
      <div class="chart-area">
        <div v-loading="loading" class="chart-wrapper">
          <div ref="chartRef" class="chart-container"></div>
          
          <!-- 时间轴指示器 -->
          <div class="timeline-indicator" v-if="cubeData.dates.length">
            <div class="current-date">
              <el-icon><Calendar /></el-icon>
              {{ currentDate }}
            </div>
            <el-slider
              v-model="currentTimeIndex"
              :max="maxTimeIndex"
              :show-tooltip="false"
              @change="highlightCurrentTime"
            />
            <div class="date-range">
              <span>{{ cubeData.dates[0] }}</span>
              <span>{{ cubeData.dates[cubeData.dates.length - 1] }}</span>
            </div>
          </div>

          <!-- 实时统计面板 -->
          <div class="stats-panel" v-if="cubeData.dates.length">
            <h4>
              <el-icon><TrendCharts /></el-icon>
              实时统计
            </h4>
            <div class="stats-grid">
              <div class="stat-item">
                <div class="stat-label">平均涨跌</div>
                <div class="stat-value" :class="currentStats.avgChange >= 0 ? 'positive' : 'negative'">
                  {{ currentStats.avgChange >= 0 ? '+' : '' }}{{ currentStats.avgChange }}%
                </div>
              </div>
              <div class="stat-item">
                <div class="stat-label">最大涨幅</div>
                <div class="stat-value positive">
                  +{{ currentStats.maxGain }}%
                </div>
              </div>
              <div class="stat-item">
                <div class="stat-label">最大跌幅</div>
                <div class="stat-value negative">
                  {{ currentStats.maxLoss }}%
                </div>
              </div>
              <div class="stat-item">
                <div class="stat-label">波动率</div>
                <div class="stat-value">
                  {{ currentStats.volatility }}%
                </div>
              </div>
            </div>
          </div>

          <!-- 图例说明 -->
          <div class="legend-panel">
            <h4>货币对列表</h4>
            <div class="legend-items">
              <div 
                v-for="(symbol, idx) in filteredData.symbols" 
                :key="idx"
                class="legend-item"
              >
                <span class="legend-marker" :style="{ backgroundColor: `hsl(${idx * 45}, 70%, 60%)` }"></span>
                <span class="legend-label">{{ symbol.symbol }}</span>
                <span class="legend-name">{{ symbol.name }}</span>
              </div>
            </div>
          </div>
        </div>

        <!-- AI智能助手面板 -->
        <div v-if="showAiPanel" class="ai-panel">
          <div class="ai-header">
            <h4>
              <el-icon><MagicStick /></el-icon>
              AI分析助手
            </h4>
            <el-button text @click="showAiPanel = false">
              <el-icon><Close /></el-icon>
            </el-button>
          </div>
          
          <div v-if="aiAnalyzing" class="ai-loading">
            <el-icon class="is-loading"><Loading /></el-icon>
            <span>AI正在分析数据...</span>
          </div>
          
          <div v-else-if="aiInsights.length > 0" class="ai-insights">
            <div
              v-for="(insight, idx) in aiInsights"
              :key="idx"
              class="insight-card"
              :class="`importance-${insight.importance}`"
            >
              <div class="insight-icon">{{ insight.icon }}</div>
              <div class="insight-content">
                <div class="insight-title">{{ insight.title }}</div>
                <div class="insight-text">{{ insight.content }}</div>
              </div>
            </div>
          </div>
          
          <div class="ai-actions">
            <el-button size="small" @click="analyzeData" :loading="aiAnalyzing">
              <el-icon><Refresh /></el-icon>
              重新分析
            </el-button>
          </div>
        </div>

        <!-- AI助手折叠按钮 -->
        <el-button
          v-if="!showAiPanel"
          class="ai-toggle-btn"
          type="primary"
          circle
          @click="showAiPanel = true"
        >
          <el-icon><MagicStick /></el-icon>
        </el-button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.data-cube-container {
  width: 100%;
  height: 100vh;
  background: linear-gradient(135deg, #2d3748 0%, #1a202c 100%);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.cube-header {
  background: linear-gradient(135deg, rgba(99, 102, 241, 0.1), rgba(139, 92, 246, 0.1));
  border-bottom: 1px solid rgba(255, 255, 255, 0.1);
  padding: 24px 32px;
  backdrop-filter: blur(10px);
}

.header-content {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.title-section {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.page-title {
  font-size: 28px;
  font-weight: 700;
  color: #ffffff;
  display: flex;
  align-items: center;
  gap: 12px;
  margin: 0;
  text-shadow: 0 2px 4px rgba(0, 0, 0, 0.3);
}

.title-icon {
  font-size: 32px;
  color: #667eea;
}

.page-subtitle {
  font-size: 14px;
  color: #cbd5e0;
  margin: 0;
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.2);
}

.cube-content {
  flex: 1;
  display: flex;
  gap: 24px;
  padding: 24px;
  overflow: hidden;
}

.control-panel {
  width: 320px;
  background: rgba(55, 65, 81, 0.95);
  border-radius: 16px;
  border: 1px solid rgba(255, 255, 255, 0.2);
  padding: 24px;
  overflow-y: auto;
  backdrop-filter: blur(10px);
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.3);
}

.panel-section {
  margin-bottom: 20px;
}

.section-title {
  font-size: 16px;
  font-weight: 600;
  color: #ffffff;
  margin: 0 0 16px 0;
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.3);
}

.timeline-controls {
  display: flex;
  gap: 12px;
  margin-top: 16px;
}

.chart-area {
  flex: 1;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.chart-wrapper {
  flex: 1;
  background: rgba(30, 41, 59, 0.8);
  border-radius: 16px;
  border: 2px solid rgba(99, 102, 241, 0.3);
  padding: 24px;
  position: relative;
  backdrop-filter: blur(10px);
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.3);
}

.chart-container {
  width: 100%;
  height: calc(100% - 120px);
}

.timeline-indicator {
  position: absolute;
  bottom: 24px;
  left: 24px;
  right: 24px;
  background: rgba(15, 23, 42, 0.9);
  padding: 16px 20px;
  border-radius: 12px;
  border: 1px solid rgba(255, 255, 255, 0.2);
  backdrop-filter: blur(10px);
}

.current-date {
  font-size: 16px;
  font-weight: 600;
  color: #667eea;
  margin-bottom: 12px;
  display: flex;
  align-items: center;
  gap: 8px;
}

.date-range {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
  color: #94a3b8;
  margin-top: 8px;
}

.stats-panel {
  position: absolute;
  bottom: 100px;
  left: 24px;
  background: rgba(30, 41, 59, 0.9);
  padding: 12px;
  border-radius: 12px;
  border: 1px solid rgba(255, 255, 255, 0.2);
  min-width: 160px;
  pointer-events: auto;
  backdrop-filter: blur(10px);
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.4);
}

.stats-panel h4 {
  font-size: 10px;
  font-weight: 600;
  color: #f1f5f9;
  margin: 0 0 6px 0;
  display: flex;
  align-items: center;
  gap: 4px;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 5px;
}

.stat-item {
  padding: 4px 6px;
  background: rgba(30, 41, 59, 0.5);
  border-radius: 4px;
  border: 1px solid rgba(148, 163, 184, 0.1);
}

.stat-label {
  font-size: 8px;
  color: #94a3b8;
  margin-bottom: 1px;
}

.stat-value {
  font-size: 11px;
  font-weight: 700;
  color: #f1f5f9;
}

.stat-value.positive {
  color: #22c55e;
}

.stat-value.negative {
  color: #ef4444;
}

.filter-actions {
  margin-top: 12px;
  display: flex;
  justify-content: space-between;
  gap: 8px;
}

.filter-actions :deep(.el-button) {
  flex: 1;
  background: rgba(99, 102, 241, 0.15) !important;
  border: 1px solid rgba(99, 102, 241, 0.4) !important;
  color: #a5b4fc !important;
  font-weight: 500;
  transition: all 0.3s ease;
}

.filter-actions :deep(.el-button:hover) {
  background: rgba(99, 102, 241, 0.25) !important;
  border-color: rgba(99, 102, 241, 0.6) !important;
  color: #c7d2fe !important;
  transform: translateY(-1px);
}

.header-actions {
  display: flex;
  gap: 12px;
}

.legend-panel {
  position: absolute;
  bottom: 100px;
  right: 24px;
  background: rgba(30, 41, 59, 0.9);
  padding: 12px;
  border-radius: 12px;
  border: 1px solid rgba(255, 255, 255, 0.2);
  max-width: 160px;
  max-height: 200px;
  overflow-y: auto;
  pointer-events: auto;
  backdrop-filter: blur(10px);
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.4);
}

.legend-panel h4 {
  font-size: 10px;
  font-weight: 600;
  color: #f1f5f9;
  margin: 0 0 6px 0;
}

.legend-items {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.legend-item {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 9px;
}

.legend-marker {
  width: 8px;
  height: 8px;
  border-radius: 2px;
  flex-shrink: 0;
}

.legend-label {
  font-weight: 600;
  color: #f1f5f9;
  min-width: 50px;
  font-size: 8px;
}

.legend-name {
  color: #94a3b8;
  font-size: 8px;
}

/* 滚动条样式 */
.control-panel::-webkit-scrollbar,
.legend-panel::-webkit-scrollbar {
  width: 6px;
}

.control-panel::-webkit-scrollbar-track,
.legend-panel::-webkit-scrollbar-track {
  background: rgba(51, 65, 85, 0.3);
  border-radius: 3px;
}

.control-panel::-webkit-scrollbar-thumb,
.legend-panel::-webkit-scrollbar-thumb {
  background: rgba(102, 126, 234, 0.5);
  border-radius: 3px;
}

.control-panel::-webkit-scrollbar-thumb:hover,
.legend-panel::-webkit-scrollbar-thumb:hover {
  background: rgba(102, 126, 234, 0.7);
}

/* AI智能助手面板 */
.ai-panel {
  position: absolute;
  bottom: 24px;
  right: 420px;
  width: 320px;
  background: linear-gradient(135deg, rgba(139, 92, 246, 0.1), rgba(59, 130, 246, 0.1));
  backdrop-filter: blur(20px);
  border: 1px solid rgba(139, 92, 246, 0.3);
  border-radius: 16px;
  padding: 16px;
  box-shadow: 0 20px 60px rgba(139, 92, 246, 0.2);
  pointer-events: auto;
  animation: slideInRight 0.3s ease-out;
}

@keyframes slideInRight {
  from {
    opacity: 0;
    transform: translateX(20px);
  }
  to {
    opacity: 1;
    transform: translateX(0);
  }
}

.ai-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}

.ai-header h4 {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 16px;
  font-weight: 600;
  color: #a78bfa;
  margin: 0;
}

.ai-loading {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  padding: 24px 0;
  color: #94a3b8;
  font-size: 14px;
}

.ai-loading .el-icon {
  font-size: 32px;
  color: #a78bfa;
}

.ai-insights {
  display: flex;
  flex-direction: column;
  gap: 12px;
  max-height: 400px;
  overflow-y: auto;
  margin-bottom: 16px;
}

.ai-insights::-webkit-scrollbar {
  width: 4px;
}

.ai-insights::-webkit-scrollbar-track {
  background: rgba(148, 163, 184, 0.1);
  border-radius: 2px;
}

.ai-insights::-webkit-scrollbar-thumb {
  background: rgba(139, 92, 246, 0.5);
  border-radius: 2px;
}

.insight-card {
  display: flex;
  gap: 12px;
  padding: 12px;
  background: rgba(15, 23, 42, 0.5);
  border-radius: 8px;
  border-left: 3px solid;
  transition: all 0.3s ease;
}

.insight-card:hover {
  background: rgba(15, 23, 42, 0.7);
  transform: translateX(4px);
}

.insight-card.importance-high {
  border-left-color: #ef4444;
  background: rgba(239, 68, 68, 0.1);
}

.insight-card.importance-medium {
  border-left-color: #f59e0b;
  background: rgba(245, 158, 11, 0.1);
}

.insight-card.importance-low {
  border-left-color: #10b981;
  background: rgba(16, 185, 129, 0.1);
}

.insight-icon {
  font-size: 24px;
  flex-shrink: 0;
}

.insight-content {
  flex: 1;
}

.insight-title {
  font-size: 13px;
  font-weight: 600;
  color: #e2e8f0;
  margin-bottom: 4px;
}

.insight-text {
  font-size: 12px;
  color: #94a3b8;
  line-height: 1.5;
}

.ai-actions {
  display: flex;
  justify-content: center;
}

.ai-toggle-btn {
  position: absolute;
  bottom: 24px;
  right: 344px;
  width: 48px;
  height: 48px;
  background: linear-gradient(135deg, #8b5cf6, #3b82f6);
  border: none;
  box-shadow: 0 8px 24px rgba(139, 92, 246, 0.4);
  animation: pulse 2s ease-in-out infinite;
}

@keyframes pulse {
  0%, 100% {
    box-shadow: 0 8px 24px rgba(139, 92, 246, 0.4);
  }
  50% {
    box-shadow: 0 8px 32px rgba(139, 92, 246, 0.6);
  }
}

.ai-toggle-btn:hover {
  background: linear-gradient(135deg, #7c3aed, #2563eb);
  transform: scale(1.05);
}

/* Element Plus组件样式覆盖 - 增强可见性 */
.control-panel :deep(.el-form-item__label) {
  color: #f8fafc !important;
  font-weight: 500 !important;
  font-size: 14px !important;
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.5);
}

.control-panel :deep(.el-switch__label) {
  color: #f8fafc !important;
  font-weight: 500 !important;
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.5);
}

.control-panel :deep(.el-switch__label.is-active) {
  color: #ffffff !important;
}

.control-panel :deep(.el-radio__label) {
  color: #f8fafc !important;
  font-weight: 500 !important;
}

.control-panel :deep(.el-divider) {
  border-color: rgba(255, 255, 255, 0.15) !important;
}
</style>
