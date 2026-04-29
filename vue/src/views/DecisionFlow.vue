<script setup>
import { ref, reactive, onMounted, onBeforeUnmount, computed, watch, nextTick } from 'vue'
import { ElMessage } from 'element-plus'
import * as echarts from 'echarts'
import axios from 'axios'

// 这个页面目前直接访问深度学习 API；其他普通 API 页面多数走 utils/request 的 /api 代理。
const API_BASE = 'http://127.0.0.1:8000/api/dl'

// 状态
const loading = ref(false)
const training = ref(false)
const predicting = ref(false)
const models = ref([])
const selectedModel = ref(null)
const explainResult = ref(null)
const trainingHistory = ref(null)  // 保存训练历史用于显示曲线

// 训练配置 - 投资者视角优化
const trainForm = reactive({
  symbols: ['USDCNY=X', 'DX-Y.NYB', 'GC=F'],
  target_symbol: 'USDCNY=X',
  config: {
    seq_len: 40,       // 看2个月历史，捕捉中期趋势
    hidden_size: 32,   // 简单模型避免学噪音
    num_layers: 1,     // 单层足够
    dropout: 0.3,
    epochs: 200,
    learning_rate: 0.001,
    batch_size: 32,
    horizon: 10,       // 预测2周后，适合趋势交易
    label_threshold: 0.01,  // 只预测1%以上波动，过滤噪音
    model_type: 'attention_lstm',
    use_technical_indicators: true,
    data_years: 10,    // 训练数据年限
    ensemble_runs: 3   // 集成训练次数
  }
})

// 符号选项
const symbolOptions = [
  { value: 'USDCNY=X', label: '美元/人民币' },
  { value: 'DX-Y.NYB', label: '美元指数' },
  { value: 'GC=F', label: '黄金期货' },
  { value: 'CL=F', label: '原油期货' },
  { value: 'EURUSD=X', label: '欧元/美元' }
]

// 数据年限选项
const dataYearsOptions = [
  { value: 3, label: '3年 (2022-至今)' },
  { value: 5, label: '5年 (2020-至今)' },
  { value: 7, label: '7年 (2018-至今)' },
  { value: 10, label: '10年 (全部数据)' }
]

// 集成训练次数选项
const ensembleOptions = [
  { value: 1, label: '1次 (快速)' },
  { value: 2, label: '2次 (折中)' },
  { value: 3, label: '3次 (推荐)' }
]

// 每种目标符号的最佳特征组合（基于市场相关性分析）
const defaultFeatures = {
  'USDCNY=X': ['USDCNY=X', 'DX-Y.NYB', 'GC=F'],      // 美元/人民币：跟随美元指数，与黄金负相关
  'DX-Y.NYB': ['DX-Y.NYB', 'GC=F', 'EURUSD=X'],      // 美元指数：与黄金、欧元强负相关
  'GC=F': ['GC=F', 'DX-Y.NYB', 'CL=F'],              // 黄金：与美元指数负相关，与原油正相关
  'CL=F': ['CL=F', 'DX-Y.NYB', 'GC=F'],              // 原油：与美元负相关，与黄金联动
  'EURUSD=X': ['EURUSD=X', 'DX-Y.NYB', 'GC=F']       // 欧元/美元：与美元指数强负相关
}

// 监听目标符号变化，自动更新特征符号。
// 这让新手不用手动思考每个资产应该搭配哪些输入特征。
watch(() => trainForm.target_symbol, (newTarget) => {
  if (defaultFeatures[newTarget]) {
    trainForm.symbols = [...defaultFeatures[newTarget]]
  }
})

// 图表引用
const networkChartRef = ref(null)
const lossChartRef = ref(null)
const importanceChartRef = ref(null)
let networkChart = null
let lossChart = null
let importanceChart = null

// 粒子动画
const particleCanvasRef = ref(null)
let animationId = null
let particles = []

// 加载模型列表
const loadModels = async () => {
  try {
    const res = await axios.get(`${API_BASE}/models/`)
    models.value = res.data.models || []
  } catch (error) {
    console.error('加载模型失败:', error)
  }
}

// 训练模型
const handleTrain = async () => {
  if (trainForm.symbols.length < 1) {
    ElMessage.warning('请至少选择1个数据符号')
    return
  }

  training.value = true
  
  try {
    // 根据 data_years 计算起始日期，最后通过 config.start_date 传给后端。
    const years = trainForm.config.data_years || 10
    const startDate = new Date()
    startDate.setFullYear(startDate.getFullYear() - years)
    const startDateStr = startDate.toISOString().slice(0, 10)
    
    // 确保配置值有效
    const config = {
      ...trainForm.config,
      start_date: startDateStr
    }
    
    const res = await axios.post(`${API_BASE}/train/`, {
      symbols: trainForm.symbols,
      target_symbol: trainForm.target_symbol,
      config: config
    })

    ElMessage.success('LSTM 模型训练完成！')
    
    // 显示训练结果（单独try-catch，不影响训练成功消息）
    if (res.data.history) {
      trainingHistory.value = res.data.history
      try {
        await nextTick()
        renderLossChart(res.data.history)
      } catch (chartError) {
        console.warn('渲染训练曲线失败:', chartError)
      }
    }
    
    // 刷新模型列表（单独try-catch，不影响训练成功消息）
    try {
      await loadModels()
    } catch (loadError) {
      console.error('加载模型列表失败:', loadError)
    }
    
  } catch (error) {
    console.error('训练失败:', error)
    ElMessage.error(error.response?.data?.error || '训练失败: ' + error.message)
  } finally {
    training.value = false
  }
}

// 选择模型进行预测
let currentPredictController = null  // 用于取消请求
let lastSelectedModelName = null  // 防止重复点击

const selectModel = async (model) => {
  // 验证模型对象
  if (!model || !model.path) {
    console.warn('无效的模型对象')
    return
  }
  
  // 防止重复点击同一模型（正在加载中）
  if (predicting.value && lastSelectedModelName === model.name) {
    return
  }
  
  // 取消之前的预测请求，避免用户快速点击多个模型时旧结果覆盖新结果。
  if (currentPredictController) {
    currentPredictController.abort()
    currentPredictController = null
  }
  
  currentPredictController = new AbortController()
  lastSelectedModelName = model.name
  selectedModel.value = model
  predicting.value = true
  
  try {
    const res = await axios.post(`${API_BASE}/explain/`, {
      model_path: model.path
    }, {
      signal: currentPredictController.signal,
      timeout: 30000  // 30秒超时
    })
    
    // 验证响应数据
    if (!res.data || !res.data.prediction) {
      throw new Error('响应数据格式错误')
    }
    
    explainResult.value = res.data
    
    // 加载训练历史并渲染曲线
    if (res.data.history && res.data.history.train_loss) {
      trainingHistory.value = res.data.history
      try {
        await nextTick()
        renderLossChart(res.data.history)
      } catch (chartError) {
        console.warn('渲染曲线失败:', chartError)
      }
    }
    
    // 渲染可视化（各自独立try-catch，一个失败不影响其他）
    await nextTick()
    try {
      renderNetworkChart(res.data.network_structure)
    } catch (e) { console.warn('渲染网络图失败:', e) }
    
    try {
      renderImportanceChart(res.data.feature_importance)
    } catch (e) { console.warn('渲染重要性图失败:', e) }
    
    try {
      startParticleAnimation(res.data.particle_flow, res.data.prediction)
    } catch (e) { console.warn('启动粒子动画失败:', e) }
    
  } catch (error) {
    // 忽略被取消的请求和网络中断
    if (error.name === 'CanceledError' || 
        error.code === 'ERR_CANCELED' || 
        error.code === 'ECONNABORTED') {
      return
    }
    console.error('预测失败:', error)
    // 只有真正的错误才显示消息
    if (selectedModel.value?.name === model.name) {
      ElMessage.error(error.response?.data?.error || '预测失败: ' + (error.message || '未知错误'))
    }
  } finally {
    predicting.value = false
    currentPredictController = null
  }
}

// 渲染损失曲线
const renderLossChart = (history) => {
  if (!lossChartRef.value) {
    // DOM还未准备好，延迟重试
    setTimeout(() => renderLossChart(history), 100)
    return
  }
  
  try {
    if (!lossChart) {
      lossChart = echarts.init(lossChartRef.value)
    }
  } catch (e) {
    console.warn('图表初始化失败，稍后重试:', e)
    setTimeout(() => {
      lossChart = null
      renderLossChart(history)
    }, 200)
    return
  }

  // history 来自后端训练结果，包含每个 epoch 的 train_loss/val_loss。
  const option = {
    backgroundColor: 'transparent',
    // 不设置title，使用外部卡片标题避免遮挡
    tooltip: { 
      trigger: 'axis',
      confine: true,  // 限制在图表区域内
      formatter: (params) => {
        let result = `Epoch ${params[0].axisValue}<br/>`
        params.forEach(p => {
          result += `${p.marker} ${p.seriesName}: ${p.value.toFixed(4)}<br/>`
        })
        return result
      }
    },
    legend: {
      data: ['训练损失', '验证损失'],
      textStyle: { color: '#94a3b8' },
      top: '2%',
      left: 'center'
    },
    grid: { left: '12%', right: '5%', bottom: '15%', top: '15%' },
    xAxis: {
      type: 'category',
      data: history.train_loss.map((_, i) => i + 1),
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
      {
        name: '训练损失',
        type: 'line',
        data: history.train_loss,
        smooth: true,
        lineStyle: { color: '#3b82f6' },
        itemStyle: { color: '#3b82f6' }
      },
      {
        name: '验证损失',
        type: 'line',
        data: history.val_loss,
        smooth: true,
        lineStyle: { color: '#f59e0b' },
        itemStyle: { color: '#f59e0b' }
      }
    ]
  }

  lossChart.setOption(option)
}

// 渲染网络结构图
const renderNetworkChart = (structure) => {
  if (!networkChartRef.value || !structure) {
    if (structure) setTimeout(() => renderNetworkChart(structure), 100)
    return
  }

  try {
    if (!networkChart) {
      networkChart = echarts.init(networkChartRef.value)
    }
  } catch (e) {
    console.warn('网络图初始化失败:', e)
    return
  }

  const nodes = []
  const links = []
  const categories = []

  // 生成节点
  structure.layers.forEach((layer, layerIdx) => {
    categories.push({ name: layer.name })
    
    const nodeCount = Math.min(layer.size, 8) // 限制显示节点数
    for (let i = 0; i < nodeCount; i++) {
      const activation = layer.activations ? layer.activations[i] || 0 : 0.5
      nodes.push({
        id: `${layerIdx}-${i}`,
        name: layer.labels ? layer.labels[i] : `${layer.name}_${i}`,
        x: layerIdx * 150,
        y: (i - nodeCount / 2) * 40,
        symbolSize: 15 + Math.abs(activation) * 20,
        category: layerIdx,
        value: activation,
        itemStyle: {
          color: activation > 0 
            ? `rgba(239, 68, 68, ${0.3 + Math.abs(activation) * 0.7})`  // 红涨
            : `rgba(34, 197, 94, ${0.3 + Math.abs(activation) * 0.7})`   // 绿跌
        }
      })
    }
  })

  // 生成连接
  for (let l = 0; l < structure.layers.length - 1; l++) {
    const sourceCount = Math.min(structure.layers[l].size, 8)
    const targetCount = Math.min(structure.layers[l + 1].size, 8)
    
    for (let s = 0; s < sourceCount; s++) {
      for (let t = 0; t < targetCount; t++) {
        if (Math.random() > 0.5) { // 随机显示部分连接
          links.push({
            source: `${l}-${s}`,
            target: `${l + 1}-${t}`,
            lineStyle: {
              width: Math.random() * 2 + 0.5,
              opacity: 0.3,
              curveness: 0.1
            }
          })
        }
      }
    }
  }

  const option = {
    backgroundColor: 'transparent',
    tooltip: {
      confine: true,
      formatter: (params) => {
        if (params.dataType === 'node') {
          return `${params.name}<br/>激活值: ${params.value?.toFixed(4) || 'N/A'}`
        }
        return ''
      }
    },
    series: [{
      type: 'graph',
      layout: 'none',
      data: nodes,
      links: links,
      categories: categories,
      roam: true,
      label: {
        show: false,
        position: 'bottom',
        fontSize: 9,
        color: '#94a3b8'
      },
      lineStyle: {
        color: '#667eea'
      },
      emphasis: {
        focus: 'adjacency',
        label: {
          show: true,
          fontSize: 10,
          color: '#e2e8f0'
        },
        lineStyle: {
          width: 3
        }
      }
    }]
  }

  networkChart.setOption(option)
}

// 渲染特征重要性图
const renderImportanceChart = (importance) => {
  if (!importanceChartRef.value || !importance) {
    if (importance) setTimeout(() => renderImportanceChart(importance), 100)
    return
  }

  try {
    if (!importanceChart) {
      importanceChart = echarts.init(importanceChartRef.value)
    }
  } catch (e) {
    console.warn('重要性图初始化失败:', e)
    return
  }

  const entries = Object.entries(importance).slice(0, 10)
  const names = entries.map(([name]) => name.replace(/_/g, ' ').substring(0, 12))
  const values = entries.map(([, value]) => (value * 100).toFixed(2))

  const option = {
    backgroundColor: 'transparent',
    title: {
      text: '特征贡献度 Top 10',
      textStyle: { color: '#e2e8f0', fontSize: 14 }
    },
    tooltip: {
      trigger: 'axis',
      confine: true,
      axisPointer: { type: 'shadow' }
    },
    grid: { left: '40%', right: '18%', bottom: '3%', top: '18%', containLabel: false },
    xAxis: {
      type: 'value',
      axisLine: { show: false },
      axisLabel: { show: false },
      splitLine: { show: false }
    },
    yAxis: {
      type: 'category',
      data: names.reverse(),
      axisLine: { lineStyle: { color: '#475569' } },
      axisLabel: { color: '#94a3b8', fontSize: 10 }
    },
    series: [{
      type: 'bar',
      data: values.reverse(),
      itemStyle: {
        color: new echarts.graphic.LinearGradient(0, 0, 1, 0, [
          { offset: 0, color: '#667eea' },
          { offset: 1, color: '#764ba2' }
        ])
      },
      label: {
        show: true,
        position: 'right',
        color: '#e2e8f0',
        formatter: '{c}%'
      }
    }]
  }

  importanceChart.setOption(option)
}

// 粒子动画
const startParticleAnimation = (flowData, prediction) => {
  if (!particleCanvasRef.value || !flowData) return

  const canvas = particleCanvasRef.value
  const ctx = canvas.getContext('2d')
  
  // 设置画布大小
  canvas.width = canvas.offsetWidth * 2
  canvas.height = canvas.offsetHeight * 2
  ctx.scale(2, 2)

  const width = canvas.offsetWidth
  const height = canvas.offsetHeight

  // 停止之前的动画
  if (animationId) {
    cancelAnimationFrame(animationId)
  }

  // 初始化粒子：每个粒子代表一部分特征信息在网络层之间流动。
  particles = flowData.particles.map(p => ({
    ...p,
    progress: Math.random(),
    pathIndex: 0
  }))

  // 使用传入的预测信息
  const dir = prediction?.direction || 'neutral'
  const isUp = dir === 'up'
  const isDown = dir === 'down'
  const isNeutral = dir === 'neutral'
  
  // 获取主概率强度 (0.33-1.0 范围，归一化到 0-1)
  const mainProb = isUp ? (prediction?.up_prob || 0.5) 
                 : isDown ? (prediction?.down_prob || 0.5)
                 : (prediction?.neutral_prob || 0.5)
  // 强度：概率越高，收敛越紧密；0.33是最低（三等分），1.0是最高
  const intensity = Math.min(1, Math.max(0, (mainProb - 0.33) / 0.67))

  // 动画循环
  const animate = () => {
    ctx.clearRect(0, 0, width, height)

    // 绘制背景网格
    ctx.strokeStyle = 'rgba(71, 85, 105, 0.3)'
    ctx.lineWidth = 0.5
    for (let x = 0; x < width; x += 30) {
      ctx.beginPath()
      ctx.moveTo(x, 0)
      ctx.lineTo(x, height)
      ctx.stroke()
    }
    for (let y = 0; y < height; y += 30) {
      ctx.beginPath()
      ctx.moveTo(0, y)
      ctx.lineTo(width, y)
      ctx.stroke()
    }

    // 根据模型类型动态显示网络层
    const modelType = explainResult.value?.model_info?.metrics?.model_type || 
                      selectedModel.value?.config?.model_type || 'attention_lstm'
    const featureCount = explainResult.value?.model_info?.feature_count || 42
    const isAttention = modelType === 'attention_lstm'
    
    const layers = isAttention 
      ? [`输入(${featureCount})`, 'LSTM', 'Attention', 'Dense', '输出']
      : [`输入(${featureCount})`, 'LSTM', 'Dense', '输出']
    
    const layerCount = layers.length
    
    ctx.fillStyle = '#94a3b8'
    ctx.font = '12px sans-serif'
    ctx.textAlign = 'center'
    layers.forEach((layer, i) => {
      const x = (i + 0.5) * (width / layerCount)
      ctx.fillText(layer, x, 20)
      
      // 绘制层分隔线
      if (i < layers.length - 1) {
        const lineX = (i + 1) * (width / layerCount)
        ctx.strokeStyle = 'rgba(102, 126, 234, 0.3)'
        ctx.lineWidth = 1
        ctx.setLineDash([5, 5])
        ctx.beginPath()
        ctx.moveTo(lineX, 30)
        ctx.lineTo(lineX, height - 10)
        ctx.stroke()
        ctx.setLineDash([])
      }
    })

    // 绘制决策区域
    const upY = height * 0.25
    const downY = height * 0.75

    // 上涨区域（红色）
    const upGradient = ctx.createRadialGradient(width - 40, upY, 0, width - 40, upY, 60)
    upGradient.addColorStop(0, 'rgba(239, 68, 68, 0.4)')
    upGradient.addColorStop(1, 'rgba(239, 68, 68, 0)')
    ctx.fillStyle = upGradient
    ctx.beginPath()
    ctx.arc(width - 40, upY, 60, 0, Math.PI * 2)
    ctx.fill()
    ctx.fillStyle = '#ef4444'
    ctx.font = 'bold 14px sans-serif'
    ctx.fillText('看涨', width - 40, upY + 5)

    // 下跌区域（绿色）
    const downGradient = ctx.createRadialGradient(width - 40, downY, 0, width - 40, downY, 60)
    downGradient.addColorStop(0, 'rgba(34, 197, 94, 0.4)')
    downGradient.addColorStop(1, 'rgba(34, 197, 94, 0)')
    ctx.fillStyle = downGradient
    ctx.beginPath()
    ctx.arc(width - 40, downY, 60, 0, Math.PI * 2)
    ctx.fill()
    ctx.fillStyle = '#22c55e'
    ctx.fillText('看跌', width - 40, downY + 5)

    // 更新和绘制粒子
    particles.forEach(particle => {
      // 更新进度
      particle.progress += particle.speed * 0.005
      if (particle.progress > 1) {
        particle.progress = 0
      }

      // 计算位置
      const pathProgress = particle.progress
      const x = pathProgress * (width - 80) + 40
      
      // Y 位置：从起点渐进到目标
      const startY = height * (0.3 + particle.id % 10 * 0.04)
      const centerY = height * 0.5  // 中间位置
      const targetY = isUp ? upY : (isDown ? downY : centerY)
      
      // 全程渐进移动：使用 easeInOut 曲线
      const easeProgress = pathProgress < 0.5 
        ? 2 * pathProgress * pathProgress 
        : 1 - Math.pow(-2 * pathProgress + 2, 2) / 2
      
      // 基础 Y 位置：从 startY 渐变到 targetY
      const baseY = startY + (targetY - startY) * easeProgress
      
      // 添加波动效果（随着进度和概率强度减弱）
      // intensity 高时波动小（收敛紧密），intensity 低时波动大（分散）
      const baseAmplitude = 40 * (1 - intensity * 0.6)  // 高概率时幅度减小40%
      const waveAmplitude = baseAmplitude * (1 - pathProgress * 0.8)
      const wave = Math.sin(pathProgress * Math.PI * 4 + particle.id) * waveAmplitude
      
      // Attention 模型：在中间层有聚焦效果
      const attentionPhase = isAttention && pathProgress > 0.3 && pathProgress < 0.5
      const convergeFactor = attentionPhase ? 0.5 : 1.0
      
      let y = baseY + wave * convergeFactor
      
      // Attention 层额外聚焦到中心
      if (attentionPhase) {
        const focusT = (pathProgress - 0.3) / 0.2
        y = y * (1 - focusT * 0.2) + centerY * focusT * 0.2
      }

      // 颜色渐变：涨→红，中→黄，跌→绿
      const colorProgress = pathProgress
      let r, g, b
      if (isUp) {
        // 看涨：紫色 → 红色
        r = Math.floor(100 + colorProgress * 155)   // 100 → 255
        g = Math.floor(102 + colorProgress * (-34)) // 102 → 68
        b = Math.floor(241 + colorProgress * (-173)) // 241 → 68
      } else if (isDown) {
        // 看跌：紫色 → 绿色
        r = Math.floor(100 + colorProgress * (-66))  // 100 → 34
        g = Math.floor(102 + colorProgress * 95)     // 102 → 197
        b = Math.floor(241 + colorProgress * (-147)) // 241 → 94
      } else {
        // 中立：紫色 → 橙黄色
        r = Math.floor(100 + colorProgress * 155)    // 100 → 255
        g = Math.floor(102 + colorProgress * 83)     // 102 → 185
        b = Math.floor(241 + colorProgress * (-191)) // 241 → 50
      }
      
      // 粒子效果：根据概率强度调整大小和透明度
      const intensityBoost = 1 + intensity * 0.5  // 高概率时粒子增大50%
      const baseAlpha = 0.6 + intensity * 0.3     // 高概率时更不透明
      const particleAlpha = attentionPhase ? 1.0 : baseAlpha
      const particleSize = (attentionPhase ? particle.size * 1.3 : particle.size) * intensityBoost

      // 绘制粒子
      ctx.beginPath()
      ctx.arc(x, y, particleSize, 0, Math.PI * 2)
      ctx.fillStyle = `rgba(${r}, ${g}, ${b}, ${particleAlpha})`
      ctx.fill()
      
      // Attention 层光晕
      if (attentionPhase) {
        ctx.beginPath()
        ctx.arc(x, y, particleSize * 2, 0, Math.PI * 2)
        ctx.fillStyle = `rgba(${r}, ${g}, ${b}, 0.2)`
        ctx.fill()
      }

      // 拖尾效果
      ctx.beginPath()
      ctx.moveTo(x, y)
      ctx.lineTo(x - 20 * particle.speed, y)
      ctx.strokeStyle = `rgba(${r}, ${g}, ${b}, 0.3)`
      ctx.lineWidth = particle.size * 0.5
      ctx.stroke()
    })

    animationId = requestAnimationFrame(animate)
  }

  animate()
}

// 清理图表和动画（仅清理模型相关的可视化，保留训练曲线）
const cleanupVisualizations = () => {
  // 停止粒子动画
  if (animationId) {
    cancelAnimationFrame(animationId)
    animationId = null
  }
  particles = []
  
  // 清空canvas
  if (particleCanvasRef.value) {
    const ctx = particleCanvasRef.value.getContext('2d')
    if (ctx) {
      ctx.clearRect(0, 0, particleCanvasRef.value.width, particleCanvasRef.value.height)
    }
  }
  
  // 只清理模型相关的图表（网络结构、特征重要性），保留训练曲线
  try {
    // 不清理lossChart - 训练曲线应该保留
    if (networkChart) networkChart.clear()
    if (importanceChart) importanceChart.clear()
  } catch (e) {
    console.warn('清理图表时出错:', e)
  }
}

// 删除模型
const handleDelete = async (model) => {
  if (!model || !model.name) return
  
  const isCurrentModel = selectedModel.value?.name === model.name
  const modelName = model.name
  
  // 取消预测请求
  if (currentPredictController) {
    currentPredictController.abort()
    currentPredictController = null
  }
  
  // 先清理可视化和状态（同步操作）
  cleanupVisualizations()
  
  if (isCurrentModel) {
    selectedModel.value = null
    explainResult.value = null
    trainingHistory.value = null
    predicting.value = false
    lastSelectedModelName = null
  }
  
  // 使用setTimeout确保DOM更新完成后再修改模型列表
  setTimeout(async () => {
    // 从本地列表中移除
    const modelIndex = models.value.findIndex(m => m.name === modelName)
    if (modelIndex !== -1) {
      models.value.splice(modelIndex, 1)
    }
    
    try {
      await axios.delete(`${API_BASE}/models/${modelName}/delete/`, {
        timeout: 10000
      })
      ElMessage.success('模型已删除')
    } catch (error) {
      if (error.code !== 'ERR_CANCELED') {
        ElMessage.error('删除失败')
      }
      // 出错时重新加载列表
      await loadModels()
    }
  }, 50)
}

// 格式化日期
const formatDate = (dateStr) => {
  if (!dateStr) return '-'
  return new Date(dateStr).toLocaleString('zh-CN')
}

// 格式化指标
const formatMetric = (value) => {
  if (value === undefined || value === null) return '-'
  return (value * 100).toFixed(2) + '%'
}

// 生命周期
onMounted(() => {
  loadModels()
  
  window.addEventListener('resize', () => {
    networkChart?.resize()
    lossChart?.resize()
    importanceChart?.resize()
  })
})

onBeforeUnmount(() => {
  if (animationId) {
    cancelAnimationFrame(animationId)
  }
  networkChart?.dispose()
  lossChart?.dispose()
  importanceChart?.dispose()
})
</script>

<template>
  <div class="decision-flow-container">
    <!-- 顶部标题 -->
    <div class="page-header">
      <div class="header-content">
        <div class="title-section">
          <h1 class="page-title">
            <span class="title-icon">🌊</span>
            AI 决策流
          </h1>
          <p class="page-subtitle">Neural Decision Flow - LSTM/Attention 深度学习可视化</p>
        </div>
      </div>
    </div>

    <div class="main-content">
      <!-- 左侧：训练配置 & 模型列表 -->
      <div class="left-panel">
        <!-- 训练配置 -->
        <div class="panel-card">
          <h3 class="panel-title">
            <el-icon><Setting /></el-icon>
            训练配置
          </h3>
          
          <el-form label-position="top" size="small">
            <!-- 目标符号 + 特征符号 并排 -->
            <el-row :gutter="8">
              <el-col :span="10">
                <el-form-item label="目标">
                  <el-select v-model="trainForm.target_symbol" style="width: 100%">
                    <el-option
                      v-for="opt in symbolOptions"
                      :key="opt.value"
                      :label="opt.label"
                      :value="opt.value"
                    />
                  </el-select>
                </el-form-item>
              </el-col>
              <el-col :span="14">
                <el-form-item label="特征" class="feature-select">
                  <el-select v-model="trainForm.symbols" multiple collapse-tags collapse-tags-tooltip :max-collapse-tags="0" style="width: 100%;">
                    <el-option
                      v-for="opt in symbolOptions"
                      :key="opt.value"
                      :label="opt.label"
                      :value="opt.value"
                    />
                  </el-select>
                </el-form-item>
              </el-col>
            </el-row>

            <el-row :gutter="5">
              <el-col :span="8">
                <el-form-item label="序列长度">
                  <el-input-number v-model="trainForm.config.seq_len" :min="5" :max="50" size="small" style="width: 100%" class="compact-input" />
                </el-form-item>
              </el-col>
              <el-col :span="8">
                <el-form-item label="隐藏层">
                  <el-input-number v-model="trainForm.config.hidden_size" :min="16" :max="256" :step="16" size="small" style="width: 100%" class="compact-input" />
                </el-form-item>
              </el-col>
              <el-col :span="8">
                <el-form-item label="LSTM层数">
                  <el-input-number v-model="trainForm.config.num_layers" :min="1" :max="4" size="small" style="width: 100%" class="compact-input" />
                </el-form-item>
              </el-col>
            </el-row>

            <el-row :gutter="5">
              <el-col :span="8">
                <el-form-item label="训练轮数">
                  <el-input-number v-model="trainForm.config.epochs" :min="10" :max="500" :step="10" size="small" style="width: 100%" class="compact-input" />
                </el-form-item>
              </el-col>
              <el-col :span="8">
                <el-form-item label="预测天数">
                  <el-input-number v-model="trainForm.config.horizon" :min="1" :max="30" size="small" style="width: 100%" class="compact-input" />
                </el-form-item>
              </el-col>
              <el-col :span="8">
                <el-form-item label="模型类型">
                   <el-select v-model="trainForm.config.model_type" size="small" style="width: 100%">
                    <el-option label="LSTM" value="lstm" />
                    <el-option label="Attention" value="attention_lstm" />
                  </el-select>
                </el-form-item>
              </el-col>
            </el-row>

            <!-- 训练数据 + 集成训练 并排 -->
            <div class="form-row">
              <el-form-item label="训练数据" style="flex: 1;">
                <el-select v-model="trainForm.config.data_years" size="small" style="width: 100%;">
                  <el-option
                    v-for="opt in dataYearsOptions"
                    :key="opt.value"
                    :label="opt.label"
                    :value="opt.value"
                  />
                </el-select>
              </el-form-item>
              <el-form-item label="集成" style="flex: 1;">
                <el-select v-model="trainForm.config.ensemble_runs" size="small" style="width: 100%;">
                  <el-option
                    v-for="opt in ensembleOptions"
                    :key="opt.value"
                    :label="opt.label"
                    :value="opt.value"
                  />
                </el-select>
              </el-form-item>
            </div>

            <el-form-item>
              <el-checkbox v-model="trainForm.config.use_technical_indicators">
                使用技术指标 (RSI/MACD/布林带)
              </el-checkbox>
            </el-form-item>

            <el-button type="primary" @click="handleTrain" :loading="training" size="small" style="width: 100%; margin-top: 1px; height: 20px;">
              <el-icon v-if="!training"><VideoPlay /></el-icon>
              {{ training ? '训练中...' : '开始训练' }}
            </el-button>
          </el-form>
        </div>

        <!-- 模型列表 -->
        <div class="panel-card model-panel">
          <h3 class="panel-title">
            <el-icon><Cpu /></el-icon>
            模型列表
          </h3>
          
          <div v-if="models.length === 0" class="empty-tip">
            暂无模型，请先训练
          </div>
          
          <div v-else class="model-list">
            <div
              v-for="model in models"
              :key="model.name"
              class="model-item"
              :class="{ active: selectedModel?.name === model.name }"
              @click="selectModel(model)"
            >
              <div class="model-info">
                <div class="model-name">{{ model.name }}</div>
                <div class="model-meta">
                  <span>F1: {{ formatMetric(model.metrics?.f1) }}</span>
                  <span>{{ model.feature_count }} 特征</span>
                </div>
              </div>
              <el-button
                type="danger"
                size="small"
                circle
                @click.stop="handleDelete(model)"
              >
                <el-icon><Delete /></el-icon>
              </el-button>
            </div>
          </div>
        </div>

      </div>

      <!-- 右侧：可视化区域 -->
      <div class="right-panel">
        <!-- 粒子流动画 -->
        <div class="visualization-card main-viz">
          <div class="viz-header">
            <h3>
              <span class="glow-text">决策粒子流</span>
            </h3>
            <div v-if="explainResult" class="prediction-badge" :class="explainResult.prediction?.direction">
              <span class="direction">{{ explainResult.prediction?.direction === 'up' ? '↑ 看涨' : explainResult.prediction?.direction === 'down' ? '↓ 看跌' : '➖ 中性' }}</span>
              <span class="probability">{{ ((explainResult.prediction?.direction === 'up' ? explainResult.prediction?.up_prob : explainResult.prediction?.direction === 'down' ? explainResult.prediction?.down_prob : explainResult.prediction?.neutral_prob) * 100).toFixed(1) }}%</span>
            </div>
            <!-- 三分类概率详情 -->
            <div v-if="explainResult && explainResult.prediction?.up_prob" class="prob-details">
              <span class="up">涨{{ (explainResult.prediction.up_prob * 100).toFixed(0) }}%</span>
              <span class="neutral">中{{ (explainResult.prediction.neutral_prob * 100).toFixed(0) }}%</span>
              <span class="down">跌{{ (explainResult.prediction.down_prob * 100).toFixed(0) }}%</span>
            </div>
          </div>
          
          <div class="particle-container">
            <canvas ref="particleCanvasRef" class="particle-canvas"></canvas>
            <div v-if="!explainResult && !predicting" class="placeholder">
              <el-icon class="placeholder-icon"><Connection /></el-icon>
              <p>选择模型以查看决策流</p>
            </div>
            <div v-if="predicting" class="loading-overlay">
              <el-icon class="is-loading"><Loading /></el-icon>
              <p>分析中...</p>
            </div>
          </div>
        </div>

        <!-- 下方三栏统一布局 -->
        <div class="bottom-row">
          <!-- 训练曲线 -->
          <div class="visualization-card">
            <h3>训练曲线</h3>
            <div class="chart-container">
              <div v-show="!trainingHistory" class="chart-placeholder">
                <span>训练后显示</span>
              </div>
              <div ref="lossChartRef" v-show="trainingHistory" style="width: 100%; height: 100%;"></div>
            </div>
          </div>

          <!-- 网络结构 -->
          <div class="visualization-card">
            <h3>神经网络结构</h3>
            <div ref="networkChartRef" class="chart-container">
              <div v-if="!explainResult" class="chart-placeholder">
                <span>选择模型查看</span>
              </div>
            </div>
          </div>

          <!-- 特征重要性 -->
          <div class="visualization-card">
            <h3>特征贡献度</h3>
            <div ref="importanceChartRef" class="chart-container">
              <div v-if="!explainResult" class="chart-placeholder">
                <span>选择模型查看</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.decision-flow-container {
  width: 100%;
  min-height: calc(100vh - 72px);
  background: linear-gradient(135deg, #0f172a 0%, #1e1b4b 50%, #0f172a 100%);
  padding: 24px;
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
  overflow-y: auto;
  border-radius: 16px;
}

.page-header {
  margin-bottom: 20px;
  flex-shrink: 0;
}

.header-content {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.page-title {
  font-size: 28px;
  font-weight: 700;
  color: #ffffff;
  margin: 0;
  display: flex;
  align-items: center;
  gap: 12px;
}

.title-icon {
  font-size: 32px;
}

.page-subtitle {
  color: #94a3b8;
  margin: 5px 0 0;
  font-size: 14px;
}

.main-content {
  display: flex;
  gap: 20px;
  flex: 1;
  min-height: 0;
  overflow: hidden;
}

.left-panel {
  width: 280px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-height: 0;
}

.left-panel > .panel-card:first-child {
  flex-shrink: 1;
  max-height: 50%;
  overflow-y: auto;
}

.model-panel {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 150px;
  overflow: hidden;
}

.form-row {
  display: flex;
  gap: 10px;
}

.right-panel {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 15px;
}

.panel-card {
  background: rgba(30, 41, 59, 0.8);
  border-radius: 10px;
  padding: 10px;
  border: 1px solid rgba(148, 163, 184, 0.1);
  flex-shrink: 0; /* 训练配置区域不收缩 */
}

.panel-title {
  font-size: 13px;
  font-weight: 600;
  color: #e2e8f0;
  margin: 0 0 6px;
  display: flex;
  align-items: center;
  gap: 6px;
}

.visualization-card {
  background: rgba(30, 41, 59, 0.8);
  border-radius: 16px;
  padding: 20px;
  border: 1px solid rgba(148, 163, 184, 0.1);
  backdrop-filter: blur(10px);
}

.visualization-card h3 {
  font-size: 16px;
  font-weight: 600;
  color: #e2e8f0;
  margin: 0 0 15px;
}

.visualization-card.main-viz {
  flex: 1;
  min-height: 350px;
}

.viz-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 15px;
}

.viz-header h3 {
  margin: 0;
}

.glow-text {
  background: linear-gradient(90deg, #667eea, #764ba2, #f093fb);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
  animation: glow 2s ease-in-out infinite alternate;
}

@keyframes glow {
  from { filter: drop-shadow(0 0 5px rgba(102, 126, 234, 0.5)); }
  to { filter: drop-shadow(0 0 15px rgba(102, 126, 234, 0.8)); }
}

.prediction-badge {
  display: flex;
  gap: 10px;
  align-items: center;
  padding: 8px 16px;
  border-radius: 20px;
  font-weight: 600;
}

.prediction-badge.up {
  background: rgba(239, 68, 68, 0.2);
  border: 1px solid #ef4444;
  color: #ef4444;  /* 红涨 */
}

.prediction-badge.down {
  background: rgba(34, 197, 94, 0.2);
  border: 1px solid #22c55e;
  color: #22c55e;  /* 绿跌 */
}

.prediction-badge.neutral {
  background: rgba(156, 163, 175, 0.2);
  border: 1px solid #9ca3af;
  color: #9ca3af;  /* 灰色中性 */
}

.prediction-badge .direction {
  font-size: 16px;
}

.prediction-badge .probability {
  font-size: 20px;
}

.prob-details {
  display: flex;
  gap: 12px;
  font-size: 16px;
  font-weight: 600;
  margin-left: 15px;
}

.prob-details .up {
  color: #ef4444;
}

.prob-details .neutral {
  color: #9ca3af;
}

.prob-details .down {
  color: #22c55e;
}

.particle-container {
  position: relative;
  height: calc(100% - 50px);
  min-height: 280px;
  background: rgba(15, 23, 42, 0.5);
  border-radius: 12px;
  overflow: hidden;
}

.particle-canvas {
  width: 100%;
  height: 100%;
}

.placeholder {
  position: absolute;
  top: 50%;
  left: 50%;
  transform: translate(-50%, -50%);
  text-align: center;
  color: #64748b;
}

.placeholder-icon {
  font-size: 48px;
  margin-bottom: 10px;
}

.loading-overlay {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  background: rgba(15, 23, 42, 0.8);
  color: #94a3b8;
}

.loading-overlay .el-icon {
  font-size: 32px;
  margin-bottom: 10px;
}

.bottom-row {
  display: flex;
  gap: 15px;
  height: 300px;
  min-height: 300px;
}

.bottom-row .visualization-card {
  flex: 1;
  min-width: 0; /* 防止 flex 子元素溢出 */
  overflow: hidden;
}

.bottom-row .visualization-card h3 {
  font-size: 14px;
  margin-bottom: 10px;
}

.chart-placeholder {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 100%;
  color: #64748b;
  font-size: 13px;
}

.bottom-row .chart-container {
  height: calc(100% - 40px);
}

.chart-container {
  height: calc(100% - 30px);
  min-height: 200px;
}

.model-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  flex: 1;
  overflow-y: auto;
  min-height: 100px;
  max-height: 100%;
}

.model-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 10px 12px;
  background: rgba(51, 65, 85, 0.5);
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.2s;
  border: 1px solid transparent;
}

.model-item:hover {
  background: rgba(71, 85, 105, 0.5);
}

.model-item.active {
  border-color: #667eea;
  background: rgba(102, 126, 234, 0.1);
}

.model-name {
  font-size: 13px;
  font-weight: 500;
  color: #e2e8f0;
  margin-bottom: 4px;
}

.model-meta {
  font-size: 11px;
  color: #94a3b8;
  display: flex;
  gap: 10px;
}

.empty-tip {
  text-align: center;
  color: #64748b;
  padding: 20px;
  font-size: 13px;
}

/* Element Plus 样式覆盖 - 超紧凑布局 */
:deep(.el-form-item) {
  margin-bottom: 4px;
}

:deep(.el-form-item__label) {
  padding-bottom: 0 !important;
  margin-bottom: 2px !important;
  line-height: 1.2 !important;
  color: #e2e8f0 !important;
  font-size: 12px !important;
  font-weight: 500 !important;
}

:deep(.el-input__wrapper),
:deep(.el-select__wrapper),
:deep(.el-input-number) {
  background: rgba(51, 65, 85, 0.5) !important;
  border-color: rgba(71, 85, 105, 0.5) !important;
}

/* 特征选择框单行显示 */
.feature-select :deep(.el-select__wrapper) {
  flex-wrap: nowrap !important;
}
.feature-select :deep(.el-select__selection) {
  flex-wrap: nowrap !important;
  overflow: hidden !important;
}
.feature-select :deep(.el-tag) {
  max-width: 50px !important;
}
.feature-select :deep(.el-tag .el-tag__content) {
  max-width: 20px !important;
  overflow: hidden !important;
  text-overflow: ellipsis !important;
}

/* 输入框美化 */
.compact-input :deep(.el-input__wrapper) {
  padding-left: 0 !important;
  padding-right: 0 !important;
  box-shadow: none !important;
  background: rgba(255, 255, 255, 0.1) !important;
  border: 1px solid rgba(255, 255, 255, 0.2) !important;
  height: 22px !important;
  line-height: 22px !important;
  padding-top: 0 !important;
  padding-bottom: 0 !important;
}
.compact-input :deep(.el-input-number__decrease),
.compact-input :deep(.el-input-number__increase) {
  background: rgba(255, 255, 255, 0.9) !important;
  border-color: transparent !important;
  color: #1e293b !important;
  width: 20px !important;
  height: 20px !important;
  line-height: 20px !important;
  top: 1px !important;
  font-weight: bold !important;
  font-size: 11px !important;
}
.compact-input :deep(.el-input-number__decrease) {
  left: 1px !important;
  border-radius: 2px !important;
}
.compact-input :deep(.el-input-number__increase) {
  right: 1px !important;
  border-radius: 2px !important;
}
.compact-input :deep(.el-input-number__decrease:hover),
.compact-input :deep(.el-input-number__increase:hover) {
  color: #667eea !important;
  background: #ffffff !important;
}
.compact-input :deep(.el-input__inner) {
  text-align: center !important;
  font-size: 12px !important;
  font-weight: 600 !important;
  color: #ffffff !important;
  height: 22px !important;
  line-height: 22px !important;
}

:deep(.el-select__placeholder),
:deep(.el-select__selected-item),
:deep(.el-select .el-select__wrapper),
:deep(.el-select .el-select__selection) {
  color: #ffffff !important;
}

:deep(.el-tag) {
  background: rgba(102, 126, 234, 0.3) !important;
  border-color: rgba(102, 126, 234, 0.5) !important;
  color: #ffffff !important;
}

:deep(.el-slider__runway) {
  background: rgba(71, 85, 105, 0.5);
}

:deep(.el-slider__bar) {
  background: linear-gradient(90deg, #667eea, #764ba2);
}
</style>
