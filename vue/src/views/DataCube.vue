<script setup>
import { ref, onMounted, onUnmounted, computed, watch, nextTick } from 'vue'
import { ElMessage } from 'element-plus'
import * as THREE from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls'
import { Line2 } from 'three/examples/jsm/lines/Line2'
import { LineMaterial } from 'three/examples/jsm/lines/LineMaterial'
import { LineGeometry } from 'three/examples/jsm/lines/LineGeometry'
import axios from 'axios'

// 3D 魔方页面同时调用数据接口和 AI 接口，因此这里使用后端 API 根地址。
const API_BASE = 'http://127.0.0.1:8000/api'

// 状态管理
const loading = ref(true)
const chartRef = ref(null)

// Three.js 对象
let scene = null
let camera = null
let renderer = null
let orbitControls = null
let points = null
let gridHelper = null
let animationId = null

// 鼠标悬停交互
let raycaster = null
let mouse = null
let pointDataMap = []  // 存储每个点的数据

// Tooltip 状态
const tooltipVisible = ref(false)
const tooltipX = ref(0)
const tooltipY = ref(0)
const tooltipData = ref({
  symbol: '',
  name: '',
  date: '',
  value: 0,
  change: 0
})

// 数据
const cubeData = ref({
  dates: [],
  symbols: [],
  data: []
})

// 控制面板
const uiControls = ref({
  days: 30,
  playSpeed: 1000,  // 1秒更新一次，每次都渲染，保证流畅
  showGrid: true,
  autoRotate: false,  // 自动旋转（默认关闭）
  chartType: 'trajectory'  // trajectory: 轨迹图, barTrajectory: 柱状轨迹图
})

// 货币对筛选
const selectedSymbols = ref([])
const allSymbols = computed(() => cubeData.value.symbols.map(s => s.symbol))

// 轨迹线颜色（与图例匹配）- 6种易区分的颜色
const legendColors = ['#ef4444', '#f59e0b', '#22c55e', '#3b82f6', '#a855f7', '#06b6d4']

// AI助手
const aiInsights = ref([])
const aiResponse = ref('')  // AI 文本响应
const aiDisplayText = ref('')  // 打字机显示的文本
const aiSource = ref('')  // AI 来源: 'claude' | 'local'
const aiModel = ref('')  // 模型名称
const showAiPanel = ref(false)
const aiPanelMaximized = ref(false)
const aiAnalyzing = ref(false)
const chatHistory = ref([])  // 对话历史
const userQuestion = ref('')  // 用户输入
const chatContainer = ref(null)  // 聊天容器引用

// AI模型选择
const selectedModel = ref('claude-sonnet-4-5-20250929')
const availableModels = [
  { value: 'claude-sonnet-4-5-20250929', label: 'Claude Sonnet 4.5' },
  { value: 'claude-opus-4-5-20251101', label: 'Claude Opus 4.5' }
]

// 实时统计数据 - 使用筛选后的数据，确保与魔方显示匹配
const currentStats = computed(() => {
  // computed 会缓存结果；只有依赖的 cubeData/filteredData 变化时才重新计算。
  const filtered = filteredData.value
  if (!filtered.data.length || currentTimeIndex.value < 0) {
    return { avgChange: 0, maxGain: 0, maxLoss: 0, volatility: 0 }
  }
  
  const changes = filtered.data.map(symbolData => {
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
  // 根据 selectedSymbols 过滤 3D 图中显示的序列。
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
    // 后端返回的数据结构是 { dates, symbols, data }，data 是二维数组。
    const res = await axios.get(`${API_BASE}/cube/3d-data/`, {
      params: {
        days: uiControls.value.days,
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
    
    // 提示实际加载的数据量
    const actualDays = res.data.dates.length
    ElMessage.success(`成功加载 ${res.data.symbols.length} 个货币对，${actualDays} 个交易日数据`)
  } catch (error) {
    console.error('加载数据失败:', error)
    ElMessage.error(error.response?.data?.error || '数据加载失败，请稍后重试')
  } finally {
    loading.value = false
  }
}

// AI智能分析函数 - 调用 OpenAI API
const analyzeData = async () => {
  if (!cubeData.value.data.length || !cubeData.value.symbols.length) {
    return
  }
  
  aiAnalyzing.value = true
  aiInsights.value = []
  aiResponse.value = ''
  aiDisplayText.value = ''
  
  // 计算数据摘要；后端 AI 接口只需要摘要，不需要完整 3D 原始数据。
  const allChanges = cubeData.value.data.flatMap(symbolData => 
    symbolData.map(d => d?.change_pct || 0).filter(c => c !== 0)
  )
  const avgChange = allChanges.length > 0 ? allChanges.reduce((a, b) => a + b, 0) / allChanges.length : 0
  const volatility = allChanges.length > 0 ? Math.sqrt(allChanges.reduce((sum, c) => sum + Math.pow(c - avgChange, 2), 0) / allChanges.length) : 0
  
  const symbolPerformance = cubeData.value.symbols.map((symbol, idx) => {
    const changes = cubeData.value.data[idx]?.map(d => d?.change_pct || 0).filter(c => c !== 0) || []
    const avg = changes.length > 0 ? changes.reduce((a, b) => a + b, 0) / changes.length : 0
    return { name: symbol.name, change: avg }
  })
  const best = symbolPerformance.reduce((a, b) => a.change > b.change ? a : b, { name: '未知', change: 0 })
  const worst = symbolPerformance.reduce((a, b) => a.change < b.change ? a : b, { name: '未知', change: 0 })
  const anomalies = allChanges.filter(c => Math.abs(c) > 3).length
  
  try {
    const dates = cubeData.value.dates
    const response = await axios.post(`${API_BASE}/ai/analyze/`, {
      model: selectedModel.value,
      symbols: cubeData.value.symbols,
      dates: dates,
      summary: {
        avg_change: avgChange,
        volatility: volatility,
        best_performer: best,
        worst_performer: worst,
        anomalies: anomalies,
        // 添加时间范围信息
        days_requested: uiControls.value.days,
        trading_days: dates.length,
        date_range: dates.length > 0 ? `${dates[0]} ~ ${dates[dates.length - 1]}` : ''
      }
    })
    
    if (response.data.success) {
      aiSource.value = response.data.source
      aiModel.value = response.data.model
      chatHistory.value.push({ role: 'assistant', content: response.data.analysis })
    }
  } catch (error) {
    console.error('AI 分析失败:', error)
    aiSource.value = 'local'
    aiModel.value = 'rule-based'
    const fallbackText = generateLocalAnalysis(avgChange, volatility, best, worst, anomalies)
    chatHistory.value.push({ role: 'assistant', content: fallbackText })
  } finally {
    aiAnalyzing.value = false
    scrollToBottom()
  }
}

// 打字机效果
const typewriterEffect = (text) => {
  // 打字机效果只影响展示，不改变原始 AI 响应文本。
  aiDisplayText.value = ''
  let index = 0
  const speed = 20  // 每个字符的间隔（毫秒）
  
  const timer = setInterval(() => {
    if (index < text.length) {
      aiDisplayText.value += text[index]
      index++
    } else {
      clearInterval(timer)
      aiAnalyzing.value = false
    }
  }, speed)
}

// 格式化 AI 文本（Markdown 转 HTML）
const formatAiText = (text) => {
  if (!text) return ''
  return text
    .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
    .replace(/\n/g, '<br>')
}

// 本地回退分析
const generateLocalAnalysis = (avgChange, volatility, best, worst, anomalies) => {
  const trend = avgChange > 0.3 ? "上涨" : avgChange < -0.3 ? "下跌" : "横盘"
  const volLevel = volatility > 2 ? "高" : volatility > 1 ? "中等" : "低"
  
  let text = `📊 **市场概况**\n当前市场呈现${trend}态势，平均涨跌幅 ${avgChange.toFixed(2)}%，${volLevel}波动环境。\n\n`
  text += `🏆 **亮点分析**\n${best.name} 表现最佳，涨幅 +${best.change.toFixed(2)}%，领跑市场。\n\n`
  text += `⚠️ **风险提示**\n${worst.name} 表现较弱 (${worst.change.toFixed(2)}%)。`
  
  if (anomalies > 0) {
    text += `\n检测到 ${anomalies} 个异常波动点，需关注极端风险。`
  }
  
  if (avgChange > 1 && volatility < 1.5) {
    text += `\n\n💡 **操作建议**\n稳健上涨+低波动，可考虑持有或加仓。`
  } else if (avgChange < -1 && volatility > 2) {
    text += `\n\n💡 **操作建议**\n下跌+高波动环境，建议谨慎观望，控制仓位。`
  } else {
    text += `\n\n💡 **操作建议**\n市场震荡，建议灵活操作，注意止盈止损。`
  }
  
  return text
}

// 追问功能
const askQuestion = async () => {
  if (!userQuestion.value.trim() || aiAnalyzing.value) return
  
  // 用户问题会和当前数据上下文、最近对话历史一起发给后端。
  const question = userQuestion.value.trim()
  userQuestion.value = ''
  
  // 添加用户消息到历史
  chatHistory.value.push({ role: 'user', content: question })
  scrollToBottom()
  
  aiAnalyzing.value = true
  
  try {
    const dates = cubeData.value.dates
    
    // 计算每个资产的表现数据
    const assetPerformance = cubeData.value.symbols.map((symbol, idx) => {
      const changes = cubeData.value.data[idx]?.map(d => d?.change_pct || 0).filter(c => c !== 0) || []
      const avgChange = changes.length > 0 ? changes.reduce((a, b) => a + b, 0) / changes.length : 0
      const lastChange = changes.length > 0 ? changes[changes.length - 1] : 0
      return {
        name: symbol.name,
        symbol: symbol.symbol,
        avg_change: avgChange.toFixed(2),
        last_change: lastChange.toFixed(2)
      }
    })
    
    const response = await axios.post(`${API_BASE}/ai/chat/`, {
      model: selectedModel.value,
      question: question,
      context: {
        symbols: cubeData.value.symbols,
        dates: dates,
        history: chatHistory.value.slice(-6),  // 最近3轮对话
        // 添加时间范围信息
        days_requested: uiControls.value.days,
        trading_days: dates.length,
        date_range: dates.length > 0 ? `${dates[0]} ~ ${dates[dates.length - 1]}` : '',
        // 添加资产表现数据
        asset_performance: assetPerformance
      }
    })
    
    if (response.data.success) {
      aiSource.value = response.data.source
      chatHistory.value.push({ role: 'assistant', content: response.data.answer })
    }
  } catch (error) {
    console.error('对话失败:', error)
    chatHistory.value.push({ role: 'assistant', content: '抱歉，请求失败，请重试。' })
  } finally {
    aiAnalyzing.value = false
    scrollToBottom()
  }
}

// 清空对话
const clearChat = () => {
  chatHistory.value = []
  aiDisplayText.value = ''
}

// 滚动到底部
const scrollToBottom = () => {
  nextTick(() => {
    if (chatContainer.value) {
      chatContainer.value.scrollTop = chatContainer.value.scrollHeight
    }
  })
}

// 导出3D视图截图
const export3DView = () => {
  if (!renderer) {
    ElMessage.warning('请先加载数据')
    return
  }
  
  const url = renderer.domElement.toDataURL('image/png')
  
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

// 初始化 Three.js 场景
const initThreeJS = () => {
  if (!chartRef.value) return
  
  // Three.js 初始化只做一次：创建场景、相机、渲染器、灯光和交互控制器。
  const container = chartRef.value
  const width = container.clientWidth
  const height = container.clientHeight
  
  // 创建场景
  scene = new THREE.Scene()
  scene.background = new THREE.Color(0x0f172a)
  
  // 创建相机 - 拉近距离让魔方更大
  camera = new THREE.PerspectiveCamera(50, width / height, 0.1, 1000)
  camera.position.set(100, 70, 100)
  camera.lookAt(0, 0, 0)
  
  // 创建渲染器
  renderer = new THREE.WebGLRenderer({ antialias: true })
  renderer.setSize(width, height)
  renderer.setPixelRatio(window.devicePixelRatio)
  container.appendChild(renderer.domElement)
  
  // 创建轨道控制器（独立处理旋转）
  orbitControls = new OrbitControls(camera, renderer.domElement)
  orbitControls.enableDamping = true
  orbitControls.dampingFactor = 0.05
  orbitControls.autoRotate = uiControls.value.autoRotate
  orbitControls.autoRotateSpeed = 0.3  // 慢速旋转
  
  // 添加网格
  createGrid()
  
  // 添加光源
  const ambientLight = new THREE.AmbientLight(0xffffff, 0.6)
  scene.add(ambientLight)
  
  const directionalLight = new THREE.DirectionalLight(0xffffff, 0.8)
  directionalLight.position.set(100, 100, 50)
  scene.add(directionalLight)
  
  // 初始化 Raycaster 用于鼠标交互
  raycaster = new THREE.Raycaster()
  raycaster.params.Points.threshold = 5  // 点的检测阈值
  mouse = new THREE.Vector2()
  
  // 添加鼠标移动事件
  renderer.domElement.addEventListener('mousemove', onMouseMove)
  renderer.domElement.addEventListener('mouseleave', onMouseLeave)
  
  // 启动动画循环
  animate()
}

// 鼠标移动处理
const onMouseMove = (event) => {
  if (!renderer || !camera) return
  
  const rect = renderer.domElement.getBoundingClientRect()
  mouse.x = ((event.clientX - rect.left) / rect.width) * 2 - 1
  mouse.y = -((event.clientY - rect.top) / rect.height) * 2 + 1
  
  raycaster.setFromCamera(mouse, camera)
  
  // 计算 tooltip 位置（放在右上角，不遮挡魔方）
  const updateTooltipPosition = () => {
    const wrapperRect = renderer.domElement.parentElement.getBoundingClientRect()
    // 固定在右上角
    tooltipX.value = wrapperRect.width - 180
    tooltipY.value = 10
  }
  
  // 检测柱状图
  if (barGroup && barGroup.children.length > 0) {
    const intersects = raycaster.intersectObjects(barGroup.children, true)
    if (intersects.length > 0) {
      const point = intersects[0].point
      const userData = intersects[0].object.userData
      if (userData && userData.symbol) {
        tooltipData.value = userData
        updateTooltipPosition()
        tooltipVisible.value = true
        // 创建辅助线
        createHoverLines(point.x, point.y, point.z)
        return
      }
    }
  }
  
  // 检测散点图和曲面图
  if (points) {
    raycaster.params.Points.threshold = 5
    const intersects = raycaster.intersectObject(points, true)
    
    if (intersects.length > 0) {
      const intersect = intersects[0]
      const point = intersect.point
      if (pointDataMap.length > 0) {
        const idx = intersect.index !== undefined ? intersect.index : 0
        if (pointDataMap[idx]) {
          tooltipData.value = pointDataMap[idx]
          updateTooltipPosition()
          tooltipVisible.value = true
          // 创建辅助线
          createHoverLines(point.x, point.y, point.z)
          return
        }
      }
    }
  }
  
  tooltipVisible.value = false
  removeHoverLines()
}

// 鼠标离开处理
const onMouseLeave = () => {
  tooltipVisible.value = false
  removeHoverLines()
}

// 创建网格
// 立方体边框对象
let cubeFrame = null
let axesLines = []
let sideGrids = []  // 侧面网格
let hoverLines = null  // 悬停辅助线

const createGrid = () => {
  // 移除旧的网格和边框
  if (gridHelper) {
    scene.remove(gridHelper)
    gridHelper = null
  }
  if (cubeFrame) {
    scene.remove(cubeFrame)
    cubeFrame = null
  }
  axesLines.forEach(line => scene.remove(line))
  axesLines = []
  sideGrids.forEach(g => scene.remove(g))
  sideGrids = []
  
  if (uiControls.value.showGrid) {
    // 更亮的网格颜色
    const gridColor1 = 0x8b9cf6  // 主线更亮
    const gridColor2 = 0x5a6acf  // 次线也更亮
    
    // 立方体尺寸: 100(X) x 80(Y) x 100(Z)，中心在原点，Y范围 -40 到 40
    
    // 底部网格 (XZ平面, Y=-40)
    gridHelper = new THREE.GridHelper(100, 10, gridColor1, gridColor2)
    gridHelper.position.y = -40
    scene.add(gridHelper)
    
    // 创建侧面网格的辅助函数（只画水平线和垂直线，不画斜线）
    const createSideGrid = (width, height, divisionsW, divisionsH, position, rotation) => {
      const group = new THREE.Group()
      const material = new THREE.LineBasicMaterial({ color: gridColor1, transparent: true, opacity: 0.8 })
      
      const halfW = width / 2
      const halfH = height / 2
      const stepW = width / divisionsW
      const stepH = height / divisionsH
      
      // 水平线
      for (let i = 0; i <= divisionsH; i++) {
        const y = -halfH + i * stepH
        const points = [new THREE.Vector3(-halfW, y, 0), new THREE.Vector3(halfW, y, 0)]
        const geom = new THREE.BufferGeometry().setFromPoints(points)
        group.add(new THREE.Line(geom, material))
      }
      
      // 垂直线
      for (let i = 0; i <= divisionsW; i++) {
        const x = -halfW + i * stepW
        const points = [new THREE.Vector3(x, -halfH, 0), new THREE.Vector3(x, halfH, 0)]
        const geom = new THREE.BufferGeometry().setFromPoints(points)
        group.add(new THREE.Line(geom, material))
      }
      
      group.position.copy(position)
      if (rotation) group.rotation.copy(rotation)
      return group
    }
    
    // 左侧网格 (YZ平面, X=-50) - 100宽 x 80高
    const leftGrid = createSideGrid(100, 80, 10, 8, 
      new THREE.Vector3(-50, 0, 0), 
      new THREE.Euler(0, Math.PI / 2, 0))
    scene.add(leftGrid)
    sideGrids.push(leftGrid)
    
    // 后侧网格 (XY平面, Z=-50) - 100宽 x 80高
    const backGrid = createSideGrid(100, 80, 10, 8, 
      new THREE.Vector3(0, 0, -50), 
      new THREE.Euler(0, 0, 0))
    scene.add(backGrid)
    sideGrids.push(backGrid)
    
    // 立方体边框 - 只绘制后方三个面的边界线（根据视角动态调整）
    cubeFrame = new THREE.Group()
    const edgeMaterial = new THREE.LineBasicMaterial({ color: 0x8b9cf6, linewidth: 2 })
    
    // 定义立方体的8个顶点
    const v = {
      // 底面 (y = -40)
      lbf: new THREE.Vector3(-50, -40, 50),   // 左下前
      rbf: new THREE.Vector3(50, -40, 50),    // 右下前
      rbb: new THREE.Vector3(50, -40, -50),   // 右下后
      lbb: new THREE.Vector3(-50, -40, -50),  // 左下后
      // 顶面 (y = 40)
      ltf: new THREE.Vector3(-50, 40, 50),    // 左上前
      rtf: new THREE.Vector3(50, 40, 50),     // 右上前
      rtb: new THREE.Vector3(50, 40, -50),    // 右上后
      ltb: new THREE.Vector3(-50, 40, -50)    // 左上后
    }
    
    // 创建单条边的函数
    const createEdge = (p1, p2) => {
      const geom = new THREE.BufferGeometry().setFromPoints([p1, p2])
      return new THREE.Line(geom, edgeMaterial)
    }
    
    // 底面4条边
    cubeFrame.add(createEdge(v.lbf, v.rbf))  // 底前
    cubeFrame.add(createEdge(v.rbf, v.rbb))  // 底右
    cubeFrame.add(createEdge(v.rbb, v.lbb))  // 底后
    cubeFrame.add(createEdge(v.lbb, v.lbf))  // 底左
    
    // 顶面4条边
    cubeFrame.add(createEdge(v.ltf, v.rtf))  // 顶前
    cubeFrame.add(createEdge(v.rtf, v.rtb))  // 顶右
    cubeFrame.add(createEdge(v.rtb, v.ltb))  // 顶后
    cubeFrame.add(createEdge(v.ltb, v.ltf))  // 顶左
    
    // 4条竖边
    cubeFrame.add(createEdge(v.lbf, v.ltf))  // 左前竖
    cubeFrame.add(createEdge(v.rbf, v.rtf))  // 右前竖
    cubeFrame.add(createEdge(v.rbb, v.rtb))  // 右后竖
    cubeFrame.add(createEdge(v.lbb, v.ltb))  // 左后竖
    
    scene.add(cubeFrame)
    
    // 添加三个面的透明背景层，突出3D效果
    const faceMaterial = new THREE.MeshBasicMaterial({
      color: 0x1e3a5f,
      transparent: true,
      opacity: 0.66,
      side: THREE.DoubleSide
    })
    
    // 底面 (XZ平面, Y=-40)
    const bottomFace = new THREE.Mesh(
      new THREE.PlaneGeometry(100, 100),
      faceMaterial
    )
    bottomFace.rotation.x = -Math.PI / 2
    bottomFace.position.y = -40
    scene.add(bottomFace)
    sideGrids.push(bottomFace)
    
    // 左侧面 (YZ平面, X=-50)
    const leftFace = new THREE.Mesh(
      new THREE.PlaneGeometry(100, 80),
      faceMaterial.clone()
    )
    leftFace.rotation.y = Math.PI / 2
    leftFace.position.x = -50
    scene.add(leftFace)
    sideGrids.push(leftFace)
    
    // 后面 (XY平面, Z=-50)
    const backFace = new THREE.Mesh(
      new THREE.PlaneGeometry(100, 80),
      faceMaterial.clone()
    )
    backFace.position.z = -50
    scene.add(backFace)
    sideGrids.push(backFace)
  }
}

// 创建悬停辅助线（从点到三个面，根据视角动态调整）
const createHoverLines = (x, y, z) => {
  removeHoverLines()
  
  if (!camera) return
  
  hoverLines = new THREE.Group()
  
  // 根据相机位置决定投影方向
  const camX = camera.position.x > 0
  const camZ = camera.position.z > 0
  
  // 虚线材质 - 更醒目的黄色
  const dashMaterial = new THREE.LineDashedMaterial({
    color: 0xfbbf24,
    dashSize: 3,
    gapSize: 2,
    linewidth: 2
  })
  
  // 到底部 (Y=-40) - 垂直线（始终显示）
  const toBottomGeom = new THREE.BufferGeometry().setFromPoints([
    new THREE.Vector3(x, y, z),
    new THREE.Vector3(x, -40, z)
  ])
  const toBottomLine = new THREE.Line(toBottomGeom, dashMaterial.clone())
  toBottomLine.computeLineDistances()
  hoverLines.add(toBottomLine)
  
  // 到侧面 - 根据相机X位置决定投影到左侧还是右侧
  const sideX = camX ? -50 : 50
  const toSideGeom = new THREE.BufferGeometry().setFromPoints([
    new THREE.Vector3(x, y, z),
    new THREE.Vector3(sideX, y, z)
  ])
  const toSideLine = new THREE.Line(toSideGeom, dashMaterial.clone())
  toSideLine.computeLineDistances()
  hoverLines.add(toSideLine)
  
  // 到前/后面 - 根据相机Z位置决定投影方向
  const backZ = camZ ? -50 : 50
  const toBackGeom = new THREE.BufferGeometry().setFromPoints([
    new THREE.Vector3(x, y, z),
    new THREE.Vector3(x, y, backZ)
  ])
  const toBackLine = new THREE.Line(toBackGeom, dashMaterial.clone())
  toBackLine.computeLineDistances()
  hoverLines.add(toBackLine)
  
  // 在三个面上添加交点标记（小圆圈）
  const markerGeom = new THREE.SphereGeometry(1.5, 8, 8)
  const markerMat = new THREE.MeshBasicMaterial({ color: 0xfbbf24 })
  
  // 底部交点
  const bottomMarker = new THREE.Mesh(markerGeom, markerMat)
  bottomMarker.position.set(x, -40, z)
  hoverLines.add(bottomMarker)
  
  // 侧面交点
  const sideMarker = new THREE.Mesh(markerGeom, markerMat.clone())
  sideMarker.position.set(sideX, y, z)
  hoverLines.add(sideMarker)
  
  // 前/后面交点
  const backMarker = new THREE.Mesh(markerGeom, markerMat.clone())
  backMarker.position.set(x, y, backZ)
  hoverLines.add(backMarker)
  
  scene.add(hoverLines)
}

// 移除悬停辅助线
const removeHoverLines = () => {
  if (hoverLines) {
    hoverLines.children.forEach(line => {
      line.geometry.dispose()
      line.material.dispose()
    })
    scene.remove(hoverLines)
    hoverLines = null
  }
}

// 根据相机位置更新格线位置和边界线显示（始终在视角后方）
const updateGridPositions = () => {
  if (!camera || sideGrids.length < 2) return
  
  const leftGrid = sideGrids[0]
  const backGrid = sideGrids[1]
  
  const camX = camera.position.x > 0
  const camZ = camera.position.z > 0
  
  // 根据相机X位置决定左/右侧格线位置
  if (camX) {
    leftGrid.position.x = -50
    leftGrid.rotation.y = Math.PI / 2
  } else {
    leftGrid.position.x = 50
    leftGrid.rotation.y = -Math.PI / 2
  }
  
  // 根据相机Z位置决定前/后侧格线位置
  if (camZ) {
    backGrid.position.z = -50
    backGrid.rotation.y = 0
  } else {
    backGrid.position.z = 50
    backGrid.rotation.y = Math.PI
  }
  
  // 更新透明面板位置（跟随格线）
  if (sideGrids.length >= 5) {
    const leftFace = sideGrids[3]
    const backFace = sideGrids[4]
    
    // 左/右侧面
    if (camX) {
      leftFace.position.x = -50
      leftFace.rotation.y = Math.PI / 2
    } else {
      leftFace.position.x = 50
      leftFace.rotation.y = -Math.PI / 2
    }
    
    // 前/后面
    if (camZ) {
      backFace.position.z = -50
      backFace.rotation.y = 0
    } else {
      backFace.position.z = 50
      backFace.rotation.y = Math.PI
    }
  }
  
  // 更新边界线显示（只显示后方的边界线）
  // cubeFrame.children 顺序: 0-3底面4边, 4-7顶面4边, 8-11竖边4条
  // 底面: 0前 1右 2后 3左 | 顶面: 4前 5右 6后 7左 | 竖边: 8左前 9右前 10右后 11左后
  if (cubeFrame && cubeFrame.children.length === 12) {
    const edges = cubeFrame.children
    
    // 底面边
    edges[0].visible = !camZ  // 底前：相机在后时显示
    edges[1].visible = !camX  // 底右：相机在左时显示
    edges[2].visible = camZ   // 底后：相机在前时显示
    edges[3].visible = camX   // 底左：相机在右时显示
    
    // 顶面边
    edges[4].visible = !camZ  // 顶前
    edges[5].visible = !camX  // 顶右
    edges[6].visible = camZ   // 顶后
    edges[7].visible = camX   // 顶左
    
    // 竖边
    edges[8].visible = !camX && !camZ   // 左前竖
    edges[9].visible = camX && !camZ    // 右前竖
    edges[10].visible = camX && camZ    // 右后竖
    edges[11].visible = !camX && camZ   // 左后竖
  }
}

// 动画循环 - 旋转和数据更新在同一帧
const animate = () => {
  animationId = requestAnimationFrame(animate)
  
  // 更新轨道控制器（处理自动旋转和阻尼）
  if (orbitControls) {
    orbitControls.autoRotate = uiControls.value.autoRotate
    orbitControls.update()
  }
  
  // 根据视角更新格线位置
  updateGridPositions()
  
  // 渲染
  if (renderer && scene && camera) {
    renderer.render(scene, camera)
  }
}

// 柱状图对象组
let barGroup = null
// 轨迹线组
let linesGroup = null

// 渲染图表（支持多种类型）
const renderChart = () => {
  if (!scene) {
    initThreeJS()
  }
  
  if (!scene) return
  
  // 移除旧的图表元素
  if (points) {
    scene.remove(points)
    points.geometry.dispose()
    points.material.dispose()
    points = null
  }
  if (linesGroup) {
    linesGroup.children.forEach(child => {
      child.geometry.dispose()
      child.material.dispose()
    })
    scene.remove(linesGroup)
    linesGroup = null
  }
  if (barGroup) {
    barGroup.children.forEach(child => {
      child.geometry.dispose()
      child.material.dispose()
    })
    scene.remove(barGroup)
    barGroup = null
  }
  
  // 渲染时把后端数据归一化到固定的 3D 坐标范围内。
  const { dates, symbols, data: rawData } = filteredData.value
  
  if (!dates.length || !symbols.length) return
  
  const dateCount = dates.length
  const symbolCount = symbols.length
  
  // 归一化范围 - 确保在魔方边界内（X: -45到45, Z: -45到45, Y: -35到35）
  const xScale = 90 / Math.max(dateCount - 1, 1)
  const zScale = 90 / Math.max(symbolCount - 1, 1)
  
  // 按货币对分别计算价格范围（避免黄金和汇率差异太大）
  const symbolRanges = rawData.map(symbolData => {
    let min = Infinity, max = -Infinity
    symbolData.forEach(point => {
      if (point && point.value) {
        min = Math.min(min, point.value)
        max = Math.max(max, point.value)
      }
    })
    return { min, max, range: (max - min) || 1 }
  })
  
  // 坐标归一化函数 - 确保在魔方边界内
  const normalizeX = (dateIdx) => {
    const x = dateIdx * xScale - 45
    return Math.max(-45, Math.min(45, x))  // 强制限制在边界内
  }
  
  const normalizeZ = (symbolIdx) => {
    const z = symbolIdx * zScale - 45
    return Math.max(-45, Math.min(45, z))  // 强制限制在边界内
  }
  
  const normalizeY = (value, symbolIdx) => {
    const { min, range } = symbolRanges[symbolIdx] || { min: 0, range: 1 }
    const normalized = (value - min) / range  // 0 到 1
    const y = normalized * 60 - 30  // -30 到 30
    return Math.max(-35, Math.min(35, y))  // 强制限制在边界内
  }
  
  const currentIdx = currentTimeIndex.value
  const chartType = uiControls.value.chartType
  
  // 获取颜色（红涨绿跌）
  const getColor = (changePct) => {
    if (changePct > 0) {
      return new THREE.Color(0.94, 0.27, 0.27)  // 红色-涨
    } else {
      return new THREE.Color(0.13, 0.77, 0.37)  // 绿色-跌
    }
  }
  
  // 柱状轨迹图
  if (chartType === 'barTrajectory') {
    barGroup = new THREE.Group()
    linesGroup = new THREE.Group()
    const symbolColorHex = [0xff6b6b, 0xffd43b, 0x51cf66, 0x339af0, 0xcc5de8, 0x20c997]
    
    symbols.forEach((symbol, symbolIdx) => {
      const linePoints = []
      const lineValues = []  // 存储价格用于计算线段颜色
      
      dates.forEach((date, dateIdx) => {
        if (rawData[symbolIdx] && rawData[symbolIdx][dateIdx]) {
          const point = rawData[symbolIdx][dateIdx]
          const changePct = point.change_pct || 0
          
          const x = normalizeX(dateIdx)
          const z = normalizeZ(symbolIdx)
          const height = Math.max(5, normalizeY(point.value, symbolIdx) + 40)
          
          // 时间状态
          const isCurrent = dateIdx === currentIdx
          const isFuture = dateIdx > currentIdx
          
          // 透明度：未来暗，过去稍亮
          let opacity = isFuture ? 0.15 : (isCurrent ? 0.9 : 0.5)
          
          // 柱子：货币对颜色
          const barWidth = Math.min(xScale * 0.5, zScale * 0.5, 6)
          const geometry = new THREE.BoxGeometry(barWidth, height, barWidth)
          const symbolColor = new THREE.Color(legendColors[symbolIdx % legendColors.length])
          const material = new THREE.MeshBasicMaterial({
            color: symbolColor,
            transparent: true,
            opacity: opacity
          })
          
          const bar = new THREE.Mesh(geometry, material)
          bar.position.set(x, height / 2 - 40, z)
          
          // 存储数据用于悬停显示
          bar.userData = {
            symbol: symbol.symbol,
            name: symbol.name,
            date: date,
            value: point.value,
            change: changePct
          }
          
          // 当前柱子白色边框高亮
          if (isCurrent) {
            const edges = new THREE.EdgesGeometry(geometry)
            const edgeMat = new THREE.LineBasicMaterial({ color: 0xffffff, linewidth: 2 })
            const wireframe = new THREE.LineSegments(edges, edgeMat)
            wireframe.position.copy(bar.position)
            barGroup.add(wireframe)
          }
          
          barGroup.add(bar)
          
          // 轨迹线点
          const topY = height - 40
          linePoints.push(new THREE.Vector3(x, topY, z))
          lineValues.push({ value: point.value, dateIdx })
        }
      })
      
      // 为每段线单独创建，根据价格变化决定颜色
      if (linePoints.length > 1) {
        for (let i = 0; i < linePoints.length - 1; i++) {
          const p1 = linePoints[i]
          const p2 = linePoints[i + 1]
          const v1 = lineValues[i]
          const v2 = lineValues[i + 1]
          
          // 根据价格变化决定线段颜色：涨红跌绿
          const isUp = v2.value > v1.value
          const segmentColor = isUp ? 0xef4444 : 0x22c55e
          
          // 时间透明度
          const isFuture = v2.dateIdx > currentIdx
          const lineAlpha = isFuture ? 0.2 : 1.0
          
          const lineGeom = new LineGeometry()
          lineGeom.setPositions([p1.x, p1.y, p1.z, p2.x, p2.y, p2.z])
          
          const lineMat = new LineMaterial({
            color: segmentColor,
            linewidth: 3,
            transparent: true,
            opacity: lineAlpha,
            resolution: new THREE.Vector2(window.innerWidth, window.innerHeight)
          })
          
          const line = new Line2(lineGeom, lineMat)
          line.computeLineDistances()
          linesGroup.add(line)
        }
      }
    })
    
    scene.add(barGroup)
    scene.add(linesGroup)
    return
  }
  
  // 轨迹图渲染（默认）
  const positions = []
  const colors = []
  const sizes = []
  
  // 清空并重建点数据映射
  pointDataMap = []
  
  // 为每个货币对创建轨迹线
  linesGroup = new THREE.Group()
  const symbolColors = [0xef4444, 0xf59e0b, 0x22c55e, 0x3b82f6, 0xa855f7, 0x06b6d4]
  
  symbols.forEach((symbol, symbolIdx) => {
    const linePoints = []
    const lineValues = []  // 存储每个点的价格用于计算线段颜色
    
    dates.forEach((date, dateIdx) => {
      if (rawData[symbolIdx] && rawData[symbolIdx][dateIdx]) {
        const point = rawData[symbolIdx][dateIdx]
        const changePct = point.change_pct || 0
        
        const x = normalizeX(dateIdx)
        const y = normalizeY(point.value, symbolIdx)
        const z = normalizeZ(symbolIdx)
        
        positions.push(x, y, z)
        linePoints.push(new THREE.Vector3(x, y, z))
        lineValues.push({ value: point.value, dateIdx })
        
        // 存储点数据用于悬停显示
        pointDataMap.push({
          symbol: symbol.symbol,
          name: symbol.name,
          date: date,
          value: point.value,
          change: changePct
        })
        
        const color = getColor(changePct)
        
        // 时间高亮
        const timeDist = currentIdx - dateIdx
        const isCurrent = dateIdx === currentIdx
        const isFuture = dateIdx > currentIdx
        const isRecent = timeDist > 0 && timeDist <= 2
        
        let alpha = 1, size = 8
        if (isFuture) { alpha = 0.15; size = 4 }
        else if (isCurrent) { alpha = 1; size = 16 }
        else if (isRecent) { alpha = 0.7 - timeDist * 0.2; size = 12 - timeDist * 2 }
        else { alpha = 0.6; size = 6 }
        
        colors.push(color.r * alpha, color.g * alpha, color.b * alpha)
        sizes.push(size)
      }
    })
    
    // 为每段线单独创建，根据价格变化决定颜色
    if (linePoints.length > 1) {
      for (let i = 0; i < linePoints.length - 1; i++) {
        const p1 = linePoints[i]
        const p2 = linePoints[i + 1]
        const v1 = lineValues[i]
        const v2 = lineValues[i + 1]
        
        // 根据价格变化决定线段颜色：涨红跌绿
        const isUp = v2.value > v1.value
        const segmentColor = isUp ? 0xef4444 : 0x22c55e  // 红涨绿跌
        
        // 时间透明度
        const isFuture = v2.dateIdx > currentIdx
        const lineAlpha = isFuture ? 0.2 : 1.0
        
        const lineGeom = new LineGeometry()
        lineGeom.setPositions([p1.x, p1.y, p1.z, p2.x, p2.y, p2.z])
        
        const lineMat = new LineMaterial({
          color: segmentColor,
          linewidth: 3,
          transparent: true,
          opacity: lineAlpha,
          resolution: new THREE.Vector2(window.innerWidth, window.innerHeight)
        })
        
        const line = new Line2(lineGeom, lineMat)
        line.computeLineDistances()
        linesGroup.add(line)
      }
      
      // 在轨迹线上添加节点小球
      const baseColor = symbolColors[symbolIdx % symbolColors.length]
      linePoints.forEach((p, pIdx) => {
        const isCurrent = lineValues[pIdx]?.dateIdx === currentIdx
        const isFuture = lineValues[pIdx]?.dateIdx > currentIdx
        
        const sphereSize = isCurrent ? 2.5 : (isFuture ? 1 : 1.5)
        const sphereGeom = new THREE.SphereGeometry(sphereSize, 12, 12)
        
        const sphereAlpha = isFuture ? 0.2 : 1.0
        const sphereColor = isCurrent ? 0xffffff : baseColor
        const sphereMat = new THREE.MeshBasicMaterial({
          color: sphereColor,
          transparent: true,
          opacity: sphereAlpha
        })
        
        const sphere = new THREE.Mesh(sphereGeom, sphereMat)
        sphere.position.copy(p)
        linesGroup.add(sphere)
      })
    }
  })
  
  scene.add(linesGroup)
  
  const geometry = new THREE.BufferGeometry()
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3))
  geometry.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3))
  geometry.setAttribute('size', new THREE.Float32BufferAttribute(sizes, 1))
  
  const material = new THREE.ShaderMaterial({
    uniforms: {},
    vertexShader: `
      attribute float size;
      varying vec3 vColor;
      void main() {
        vColor = color;
        vec4 mvPosition = modelViewMatrix * vec4(position, 1.0);
        gl_PointSize = size * (300.0 / -mvPosition.z);
        gl_Position = projectionMatrix * mvPosition;
      }
    `,
    fragmentShader: `
      varying vec3 vColor;
      void main() {
        float r = distance(gl_PointCoord, vec2(0.5));
        if (r > 0.5) discard;
        float alpha = 1.0 - smoothstep(0.3, 0.5, r);
        gl_FragColor = vec4(vColor, alpha);
      }
    `,
    transparent: true,
    vertexColors: true,
    depthWrite: false
  })
  
  points = new THREE.Points(geometry, material)
  scene.add(points)
}

// 时间轴控制 - 播放和旋转完全独立（同一动画循环）
const playTimeline = () => {
  // 时间轴播放会不断推进 currentTimeIndex，让历史数据逐步高亮。
  if (isPlaying.value) {
    pauseTimeline()
    return
  }
  
  isPlaying.value = true
  
  // 时间推进（旋转在 animate 循环中独立处理）
  playInterval = setInterval(() => {
    if (currentTimeIndex.value >= maxTimeIndex.value) {
      currentTimeIndex.value = 0
    } else {
      currentTimeIndex.value++
    }
    // 更新数据点颜色和大小
    updateDataHighlight()
  }, uiControls.value.playSpeed)
}

// 轻量级数据高亮更新
const updateDataHighlight = () => {
  // 所有图表类型都完整重绘，确保轨迹线颜色正确更新
  renderChart()
  return
  
  // 以下代码保留但不执行
  const chartType = uiControls.value.chartType
  
  // 柱状图和曲面图需要完整重绘
  if (chartType === 'bar3D' || chartType === 'surface') {
    renderChart()
    return
  }
  
  // 散点图可以只更新属性
  if (!points || !points.geometry) return
  
  const { dates, symbols, data: rawData } = filteredData.value
  if (!dates.length || !symbols.length) return
  
  const colorAttr = points.geometry.getAttribute('color')
  const sizeAttr = points.geometry.getAttribute('size')
  
  if (!colorAttr || !sizeAttr) return
  
  const currentIdx = currentTimeIndex.value
  let idx = 0
  
  symbols.forEach((symbol, symbolIdx) => {
    dates.forEach((date, dateIdx) => {
      if (rawData[symbolIdx] && rawData[symbolIdx][dateIdx]) {
        const point = rawData[symbolIdx][dateIdx]
        const changePct = point.change_pct || 0
        
        // 时间距离
        const timeDist = currentIdx - dateIdx
        const isCurrent = dateIdx === currentIdx
        const isFuture = dateIdx > currentIdx
        const isRecent = timeDist > 0 && timeDist <= 2
        
        // 颜色
        let r, g, b
        if (uiControls.value.colorScheme === 'gradient') {
          if (changePct > 0) {
            r = 0.94; g = 0.27; b = 0.27
          } else {
            r = 0.13; g = 0.77; b = 0.37
          }
        } else {
          const t = (changePct + 5) / 10
          r = Math.min(1, t * 2)
          g = 1 - Math.abs(t - 0.5) * 2
          b = Math.min(1, (1 - t) * 2)
        }
        
        // 透明度和大小
        let alpha = 1, size = 10
        if (isFuture) {
          alpha = 0.15; size = 5
        } else if (isCurrent) {
          alpha = 1; size = 20
        } else if (isRecent) {
          alpha = 0.7 - timeDist * 0.2
          size = 14 - timeDist * 2
        } else {
          alpha = 0.5; size = 8
        }
        
        colorAttr.setXYZ(idx, r * alpha, g * alpha, b * alpha)
        sizeAttr.setX(idx, size)
        idx++
      }
    })
  })
  
  colorAttr.needsUpdate = true
  sizeAttr.needsUpdate = true
}

const pauseTimeline = () => {
  isPlaying.value = false
  
  if (playInterval) {
    clearInterval(playInterval)
    playInterval = null
  }
  
  updateDataHighlight()
}

const resetTimeline = () => {
  pauseTimeline()
  currentTimeIndex.value = 0
  updateDataHighlight()
}

const highlightCurrentTime = () => {
  updateDataHighlight()
}

// 监听控制变化
watch(() => uiControls.value.showGrid, () => {
  createGrid()
})


// 监听时间跨度变化，重新加载数据并清空AI对话
watch(() => uiControls.value.days, async () => {
  await loadData()
  renderChart()
  // 清空AI对话历史，因为数据已更新
  if (chatHistory.value.length > 0) {
    chatHistory.value = []
    ElMessage.info('数据范围已更新，请重新进行AI分析')
  }
})

watch(() => selectedSymbols.value, () => {
  renderChart()
}, { deep: true })

watch(() => uiControls.value.chartType, () => {
  renderChart()
})

// 窗口大小调整
const handleResize = () => {
  if (!chartRef.value || !renderer || !camera) return
  
  const width = chartRef.value.clientWidth
  const height = chartRef.value.clientHeight
  
  camera.aspect = width / height
  camera.updateProjectionMatrix()
  renderer.setSize(width, height)
}

// 清理资源
const cleanup = () => {
  if (animationId) {
    cancelAnimationFrame(animationId)
  }
  if (playInterval) {
    clearInterval(playInterval)
  }
  if (renderer) {
    renderer.dispose()
  }
  if (points) {
    points.geometry.dispose()
    points.material.dispose()
  }
}

// 生命周期
onMounted(() => {
  loadData()
  window.addEventListener('resize', handleResize)
})

onUnmounted(() => {
  // 页面离开时清理 WebGL、计时器和事件监听，避免占用 GPU/内存。
  cleanup()
  window.removeEventListener('resize', handleResize)
  // 清理鼠标事件监听
  if (renderer && renderer.domElement) {
    renderer.domElement.removeEventListener('mousemove', onMouseMove)
    renderer.domElement.removeEventListener('mouseleave', onMouseLeave)
  }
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
              <el-input-number v-model="uiControls.days" :min="7" :max="90" :step="7" />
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
          <el-radio-group v-model="uiControls.chartType" size="large">
            <el-radio label="trajectory">轨迹图</el-radio>
            <el-radio label="barTrajectory">柱状轨迹图</el-radio>
          </el-radio-group>
        </div>

        <el-divider />

        <div class="panel-section">
          <h3 class="section-title">时间轴动画</h3>
          <el-form label-position="top" size="large">
            <el-form-item label="播放速度（ms）">
              <el-input-number v-model="uiControls.playSpeed" :min="500" :max="3000" :step="100" />
            </el-form-item>
            <el-form-item>
              <el-switch v-model="uiControls.autoRotate" active-text="自动旋转" />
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
          
          <!-- 悬浮播放/暂停按钮 -->
          <div class="floating-play-btn" v-if="cubeData.dates.length" @click="playTimeline">
            <el-icon v-if="!isPlaying"><VideoPlay /></el-icon>
            <el-icon v-else><VideoPause /></el-icon>
          </div>
          
          <!-- 数据点悬停提示 -->
          <div 
            v-show="tooltipVisible" 
            class="data-tooltip"
            :style="{ left: tooltipX + 'px', top: tooltipY + 'px' }"
          >
            <div class="tooltip-title">{{ tooltipData.symbol }}</div>
            <div class="tooltip-line">{{ tooltipData.name }}</div>
            <div class="tooltip-line">日期: {{ tooltipData.date }}</div>
            <div class="tooltip-line">价格: {{ Number(tooltipData.value || 0).toFixed(4) }}</div>
            <div class="tooltip-line" :class="tooltipData.change >= 0 ? 'positive' : 'negative'">
              涨跌: {{ tooltipData.change >= 0 ? '+' : '' }}{{ Number(tooltipData.change || 0).toFixed(2) }}%
            </div>
          </div>
          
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
                <span class="legend-marker" :style="{ backgroundColor: legendColors[idx % legendColors.length] }"></span>
                <span class="legend-label">{{ symbol.symbol }}</span>
                <span class="legend-name">{{ symbol.name }}</span>
              </div>
            </div>
          </div>
        </div>

        <!-- AI智能助手面板 -->
        <div v-if="showAiPanel" class="ai-panel" :class="{ 'ai-panel-maximized': aiPanelMaximized }">
          <div class="ai-header">
            <h4>
              <el-icon><MagicStick /></el-icon>
              AI分析助手
              <span v-if="aiSource" class="ai-source-badge" :class="aiSource">
                {{ aiSource === 'claude' ? '🤖 Claude' : '📊 本地' }}
              </span>
            </h4>
            <div class="window-controls">
              <button class="win-btn win-minimize" @click="showAiPanel = false" title="最小化">
                <span>─</span>
              </button>
              <button class="win-btn win-maximize" @click="aiPanelMaximized = !aiPanelMaximized" title="最大化">
                <span>☐</span>
              </button>
              <button class="win-btn win-close" @click="showAiPanel = false" title="关闭">
                <span>✕</span>
              </button>
            </div>
          </div>
          
          <!-- 模型选择 -->
          <div class="ai-model-selector">
            <el-select v-model="selectedModel" size="small" style="width: 100%">
              <el-option
                v-for="model in availableModels"
                :key="model.value"
                :label="model.label"
                :value="model.value"
              />
            </el-select>
          </div>
          
          <div v-if="aiAnalyzing && !aiDisplayText" class="ai-loading">
            <el-icon class="is-loading"><Loading /></el-icon>
            <span>AI正在分析数据...</span>
          </div>
          
          <!-- 对话历史（可滚动） -->
          <div class="ai-chat-container" ref="chatContainer">
            <div v-for="(msg, idx) in chatHistory" :key="idx" class="chat-message" :class="msg.role">
              <div class="chat-bubble">
                <div v-html="formatAiText(msg.content)"></div>
              </div>
            </div>
            <div v-if="aiAnalyzing" class="chat-message assistant">
              <div class="chat-bubble typing">
                <span class="typing-cursor">▌</span>
              </div>
            </div>
          </div>
          
          <!-- 对话输入 -->
          <div class="ai-input-area">
            <el-input
              v-model="userQuestion"
              placeholder="继续追问..."
              size="small"
              @keyup.enter="askQuestion"
              :disabled="aiAnalyzing"
            />
            <el-button size="small" type="primary" @click="askQuestion" :loading="aiAnalyzing">
              发送
            </el-button>
          </div>
          
          <div class="ai-actions">
            <el-button size="small" @click="analyzeData" :loading="aiAnalyzing">
              <el-icon><Refresh /></el-icon>
              重新分析
            </el-button>
            <el-button size="small" @click="clearChat">
              清空对话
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

/* 悬浮播放/暂停按钮 */
.floating-play-btn {
  position: absolute;
  bottom: 100px;
  left: 40%;
  transform: translateX(-50%);
  width: 56px;
  height: 56px;
  border-radius: 50%;
  background: linear-gradient(135deg, rgba(99, 102, 241, 0.9), rgba(139, 92, 246, 0.9));
  border: 2px solid rgba(255, 255, 255, 0.3);
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  z-index: 100;
  transition: all 0.3s ease;
  box-shadow: 0 4px 20px rgba(99, 102, 241, 0.5);
}

.floating-play-btn:hover {
  transform: translateX(-50%) scale(1.1);
  box-shadow: 0 6px 30px rgba(99, 102, 241, 0.7);
}

.floating-play-btn .el-icon {
  font-size: 28px;
  color: white;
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
  color: #ef4444;  /* 红涨 */
}

.stat-value.negative {
  color: #22c55e;  /* 绿跌 */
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

/* Windows风格窗口控制按钮 */
.window-controls {
  display: flex;
  gap: 0;
}

.win-btn {
  width: 32px;
  height: 28px;
  border: none;
  background: transparent;
  color: #94a3b8;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  transition: all 0.15s ease;
}

.win-btn:hover {
  background: rgba(255, 255, 255, 0.1);
}

.win-btn span {
  line-height: 1;
}

.win-minimize:hover {
  background: rgba(255, 255, 255, 0.15);
  color: #fff;
}

.win-maximize:hover {
  background: rgba(255, 255, 255, 0.15);
  color: #fff;
}

.win-close:hover {
  background: #e81123;
  color: #fff;
}

/* 面板最大化状态 */
.ai-panel-maximized {
  position: fixed !important;
  top: 100px !important;
  left: 50% !important;
  right: auto !important;
  bottom: auto !important;
  transform: translateX(-50%);
  width: 600px !important;
  height: 70vh !important;
  z-index: 1000;
}

.ai-panel-maximized .ai-chat-container {
  max-height: calc(70vh - 200px) !important;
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

/* AI模型选择器 */
.ai-model-selector {
  margin-bottom: 12px;
}

.ai-model-selector :deep(.el-select) {
  --el-select-input-focus-border-color: rgba(139, 92, 246, 0.6);
}

.ai-model-selector :deep(.el-input__wrapper) {
  background: rgba(30, 41, 59, 0.8);
  border: 1px solid rgba(139, 92, 246, 0.3);
  box-shadow: none;
}

.ai-model-selector :deep(.el-input__inner) {
  color: #e2e8f0;
  font-size: 12px;
}

.ai-model-selector :deep(.el-select__suffix) {
  color: #a78bfa;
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
  gap: 8px;
}

/* 对话容器 */
.ai-chat-container {
  flex: 1;
  overflow-y: auto;
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  max-height: 350px;
  min-height: 200px;
}

.ai-chat-container::-webkit-scrollbar {
  width: 4px;
}

.ai-chat-container::-webkit-scrollbar-thumb {
  background: rgba(139, 92, 246, 0.5);
  border-radius: 2px;
}

.chat-message {
  display: flex;
}

.chat-message.user {
  justify-content: flex-end;
}

.chat-message.assistant {
  justify-content: flex-start;
}

.chat-bubble {
  max-width: 90%;
  padding: 10px 14px;
  border-radius: 12px;
  font-size: 13px;
  line-height: 1.6;
}

.chat-message.user .chat-bubble {
  background: linear-gradient(135deg, #6366f1, #8b5cf6);
  color: white;
  border-bottom-right-radius: 4px;
}

.chat-message.assistant .chat-bubble {
  background: rgba(30, 41, 59, 0.8);
  color: #e2e8f0;
  border-bottom-left-radius: 4px;
}

.chat-bubble.typing {
  padding: 8px 16px;
}

/* 对话输入区 */
.ai-input-area {
  display: flex;
  gap: 8px;
  margin-bottom: 12px;
}

.ai-input-area .el-input {
  flex: 1;
}

/* AI 响应样式 */
.ai-response {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
  background: rgba(15, 23, 42, 0.5);
  border-radius: 12px;
  margin-bottom: 12px;
}

.ai-text {
  font-size: 14px;
  line-height: 1.8;
  color: #e2e8f0;
}

.ai-text strong {
  color: #a78bfa;
  font-weight: 600;
}

.typing-cursor {
  animation: blink 0.8s infinite;
  color: #a78bfa;
  font-weight: bold;
}

@keyframes blink {
  0%, 50% { opacity: 1; }
  51%, 100% { opacity: 0; }
}

/* AI 来源标识 */
.ai-source-badge {
  font-size: 11px;
  padding: 2px 8px;
  border-radius: 10px;
  margin-left: 8px;
  font-weight: 500;
}

.ai-source-badge.claude {
  background: linear-gradient(135deg, #d97706, #f59e0b);
  color: #fff;
}

.ai-source-badge.local {
  background: rgba(100, 116, 139, 0.3);
  color: #94a3b8;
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

/* 数据点悬停提示框 - 白色简洁风格 */
.data-tooltip {
  position: absolute;
  z-index: 9999;
  background: #fff;
  border-radius: 4px;
  padding: 10px 14px;
  box-shadow: 0 3px 14px rgba(0, 0, 0, 0.4);
  pointer-events: none;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
  min-width: 100px;
  color: #333;
  font-size: 14px;
  line-height: 1.6;
}

.tooltip-title {
  font-weight: 600;
  font-size: 15px;
  color: #333;
  margin-bottom: 4px;
}

.tooltip-line {
  color: #555;
}

.tooltip-line.positive {
  color: #ef4444;  /* 红涨 */
}

.tooltip-line.negative {
  color: #22c55e;  /* 绿跌 */
}
</style>
