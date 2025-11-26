<script setup>
import { ref, onMounted, onUnmounted, computed, watch, nextTick } from 'vue'
import { ElMessage } from 'element-plus'
import * as THREE from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls'
import { Line2 } from 'three/examples/jsm/lines/Line2'
import { LineMaterial } from 'three/examples/jsm/lines/LineMaterial'
import { LineGeometry } from 'three/examples/jsm/lines/LineGeometry'
import axios from 'axios'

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
const aiResponse = ref('')  // AI 文本响应
const aiDisplayText = ref('')  // 打字机显示的文本
const aiSource = ref('')  // AI 来源: 'claude' | 'local'
const aiModel = ref('')  // 模型名称
const showAiPanel = ref(false)
const aiAnalyzing = ref(false)
const chatHistory = ref([])  // 对话历史
const userQuestion = ref('')  // 用户输入
const chatContainer = ref(null)  // 聊天容器引用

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
    ElMessage.success(`成功加载 ${res.data.symbols.length} 个货币对，${res.data.dates.length} 天数据`)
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
  
  // 计算数据摘要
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
    const response = await axios.post(`${API_BASE}/ai/analyze/`, {
      symbols: cubeData.value.symbols,
      dates: cubeData.value.dates,
      summary: {
        avg_change: avgChange,
        volatility: volatility,
        best_performer: best,
        worst_performer: worst,
        anomalies: anomalies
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
  
  const question = userQuestion.value.trim()
  userQuestion.value = ''
  
  // 添加用户消息到历史
  chatHistory.value.push({ role: 'user', content: question })
  scrollToBottom()
  
  aiAnalyzing.value = true
  
  try {
    const response = await axios.post(`${API_BASE}/ai/chat/`, {
      question: question,
      context: {
        symbols: cubeData.value.symbols,
        dates: cubeData.value.dates,
        history: chatHistory.value.slice(-6)  // 最近3轮对话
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
  orbitControls.autoRotateSpeed = 0.8  // 慢速旋转
  
  // 添加网格
  createGrid()
  
  // 添加光源
  const ambientLight = new THREE.AmbientLight(0xffffff, 0.6)
  scene.add(ambientLight)
  
  const directionalLight = new THREE.DirectionalLight(0xffffff, 0.8)
  directionalLight.position.set(100, 100, 50)
  scene.add(directionalLight)
  
  // 启动动画循环
  animate()
}

// 创建网格
// 立方体边框对象
let cubeFrame = null
let axesLines = []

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
  
  if (uiControls.value.showGrid) {
    // 底部网格 - 更大更清晰
    gridHelper = new THREE.GridHelper(100, 10, 0x667eea, 0x475569)
    gridHelper.position.y = -40
    scene.add(gridHelper)
    
    // 立方体边框 - 更大
    const boxGeometry = new THREE.BoxGeometry(100, 80, 100)
    const edges = new THREE.EdgesGeometry(boxGeometry)
    cubeFrame = new THREE.LineSegments(
      edges,
      new THREE.LineBasicMaterial({ color: 0x667eea, linewidth: 2, transparent: true, opacity: 0.9 })
    )
    cubeFrame.position.set(0, 0, 0)
    scene.add(cubeFrame)
    
    // 坐标轴线（更粗更亮）
    const axisMaterial = (color) => new THREE.LineBasicMaterial({ color, linewidth: 3 })
    
    // X轴（红色）- 时间
    const xGeom = new THREE.BufferGeometry().setFromPoints([
      new THREE.Vector3(-50, -40, -50),
      new THREE.Vector3(50, -40, -50)
    ])
    const xLine = new THREE.Line(xGeom, axisMaterial(0xff6b6b))
    scene.add(xLine)
    axesLines.push(xLine)
    
    // Y轴（绿色）- 价格
    const yGeom = new THREE.BufferGeometry().setFromPoints([
      new THREE.Vector3(-50, -40, -50),
      new THREE.Vector3(-50, 40, -50)
    ])
    const yLine = new THREE.Line(yGeom, axisMaterial(0x51cf66))
    scene.add(yLine)
    axesLines.push(yLine)
    
    // Z轴（蓝色）- 货币对
    const zGeom = new THREE.BufferGeometry().setFromPoints([
      new THREE.Vector3(-50, -40, -50),
      new THREE.Vector3(-50, -40, 50)
    ])
    const zLine = new THREE.Line(zGeom, axisMaterial(0x339af0))
    scene.add(zLine)
    axesLines.push(zLine)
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
  
  const { dates, symbols, data: rawData } = filteredData.value
  
  if (!dates.length || !symbols.length) return
  
  const dateCount = dates.length
  const symbolCount = symbols.length
  
  // 归一化范围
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
  
  // Y 归一化函数 - 按货币对单独归一化，确保在魔方内
  const normalizeY = (value, symbolIdx) => {
    const { min, range } = symbolRanges[symbolIdx] || { min: 0, range: 1 }
    const normalized = (value - min) / range  // 0 到 1
    const y = normalized * 50 - 25  // -25 到 25
    return Math.max(-30, Math.min(30, y))  // 强制限制
  }
  
  const currentIdx = currentTimeIndex.value
  const chartType = uiControls.value.chartType
  
  // 获取颜色
  const getColor = (changePct) => {
    if (uiControls.value.colorScheme === 'gradient') {
      if (changePct > 0) {
        return new THREE.Color(0.94, 0.27, 0.27)
      } else {
        return new THREE.Color(0.13, 0.77, 0.37)
      }
    } else {
      const t = (changePct + 5) / 10
      return new THREE.Color(
        Math.min(1, t * 2),
        1 - Math.abs(t - 0.5) * 2,
        Math.min(1, (1 - t) * 2)
      )
    }
  }
  
  // 根据图表类型渲染
  if (chartType === 'bar3D') {
    // 柱状图
    barGroup = new THREE.Group()
    
    symbols.forEach((symbol, symbolIdx) => {
      dates.forEach((date, dateIdx) => {
        if (rawData[symbolIdx] && rawData[symbolIdx][dateIdx]) {
          const point = rawData[symbolIdx][dateIdx]
          const changePct = point.change_pct || 0
          
          const x = dateIdx * xScale - 45
          const z = symbolIdx * zScale - 45
          const height = normalizeY(point.value, symbolIdx) + 40  // 从底部开始
          
          // 时间高亮
          const timeDist = currentIdx - dateIdx
          const isCurrent = dateIdx === currentIdx
          const isFuture = dateIdx > currentIdx
          
          let opacity = 0.8
          if (isFuture) opacity = 0.15
          else if (isCurrent) opacity = 1
          else if (timeDist <= 2) opacity = 0.7 - timeDist * 0.15
          
          const barWidth = Math.min(xScale * 0.6, zScale * 0.6, 8)
          const geometry = new THREE.BoxGeometry(barWidth, height, barWidth)
          const color = getColor(changePct)
          const material = new THREE.MeshLambertMaterial({
            color: color,
            transparent: true,
            opacity: opacity
          })
          
          const bar = new THREE.Mesh(geometry, material)
          bar.position.set(x, height / 2 - 40, z)
          
          if (isCurrent) {
            bar.material.emissive = new THREE.Color(0xfbbf24)
            bar.material.emissiveIntensity = 0.3
          }
          
          barGroup.add(bar)
        }
      })
    })
    
    scene.add(barGroup)
    
  } else if (chartType === 'surface') {
    // 曲面图
    const width = dateCount
    const depth = symbolCount
    const geometry = new THREE.PlaneGeometry(90, 90, width - 1, depth - 1)
    const posAttr = geometry.getAttribute('position')
    const colorArray = []
    
    for (let j = 0; j < depth; j++) {
      for (let i = 0; i < width; i++) {
        const idx = j * width + i
        const point = rawData[j] && rawData[j][i]
        
        if (point) {
          const y = normalizeY(point.value, j)
          posAttr.setY(idx, y)
          
          const color = getColor(point.change_pct || 0)
          const timeDist = currentIdx - i
          const isFuture = i > currentIdx
          let alpha = isFuture ? 0.3 : (i === currentIdx ? 1 : 0.7)
          
          colorArray.push(color.r * alpha, color.g * alpha, color.b * alpha)
        } else {
          colorArray.push(0.3, 0.3, 0.3)
        }
      }
    }
    
    geometry.setAttribute('color', new THREE.Float32BufferAttribute(colorArray, 3))
    geometry.computeVertexNormals()
    
    const material = new THREE.MeshLambertMaterial({
      vertexColors: true,
      side: THREE.DoubleSide,
      transparent: true,
      opacity: 0.9
    })
    
    points = new THREE.Mesh(geometry, material)
    points.rotation.x = -Math.PI / 2
    points.position.y = 0
    scene.add(points)
    
  } else {
    // 散点图（默认）+ 轨迹线
    const positions = []
    const colors = []
    const sizes = []
    
    // 为每个货币对创建轨迹线
    linesGroup = new THREE.Group()
    const symbolColors = [0xff6b6b, 0xffd43b, 0x51cf66, 0x339af0, 0xcc5de8, 0x20c997]
    
    symbols.forEach((symbol, symbolIdx) => {
      const linePoints = []
      const lineColors = []
      
      dates.forEach((date, dateIdx) => {
        if (rawData[symbolIdx] && rawData[symbolIdx][dateIdx]) {
          const point = rawData[symbolIdx][dateIdx]
          const changePct = point.change_pct || 0
          
          const x = dateIdx * xScale - 45
          const y = normalizeY(point.value, symbolIdx)
          const z = symbolIdx * zScale - 45
          
          positions.push(x, y, z)
          linePoints.push(new THREE.Vector3(x, y, z))
          
          const color = getColor(changePct)
          
          // 时间高亮
          const timeDist = currentIdx - dateIdx
          const isCurrent = dateIdx === currentIdx
          const isFuture = dateIdx > currentIdx
          const isRecent = timeDist > 0 && timeDist <= 2
          
          let alpha = 1, size = 12
          if (isFuture) { alpha = 0.15; size = 6 }
          else if (isCurrent) { alpha = 1; size = 24 }
          else if (isRecent) { alpha = 0.7 - timeDist * 0.2; size = 18 - timeDist * 3 }
          else { alpha = 0.6; size = 10 }
          
          colors.push(color.r * alpha, color.g * alpha, color.b * alpha)
          sizes.push(size)
          
          // 线的颜色：已播放的亮，未播放的暗
          const lineAlpha = isFuture ? 0.2 : 1.0
          lineColors.push(color.r * lineAlpha, color.g * lineAlpha, color.b * lineAlpha)
        }
      })
      
      // 创建该货币对的轨迹线（完整显示，用颜色区分已播放/未播放）
      if (linePoints.length > 1) {
        const linePositions = []
        linePoints.forEach(p => linePositions.push(p.x, p.y, p.z))
        
        const lineGeom = new LineGeometry()
        lineGeom.setPositions(linePositions)
        lineGeom.setColors(lineColors)
        
        const lineMat = new LineMaterial({
          color: 0xffffff,
          vertexColors: true,
          linewidth: 3,  // 线宽
          transparent: true,
          opacity: 1.0,
          resolution: new THREE.Vector2(window.innerWidth, window.innerHeight)
        })
        
        const line = new Line2(lineGeom, lineMat)
        line.computeLineDistances()
        linesGroup.add(line)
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
}

// 时间轴控制 - 播放和旋转完全独立（同一动画循环）
const playTimeline = () => {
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

watch(() => uiControls.value.chartType, () => {
  renderChart()
})

watch(() => uiControls.value.colorScheme, () => {
  renderChart()
})

watch(() => selectedSymbols.value, () => {
  renderChart()
}, { deep: true })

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
  cleanup()
  window.removeEventListener('resize', handleResize)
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
            <el-radio label="scatter3D">散点图</el-radio>
            <el-radio label="bar3D">柱状图</el-radio>
            <el-radio label="surface">曲面图</el-radio>
          </el-radio-group>
        </div>

        <el-divider />

        <div class="panel-section">
          <h3 class="section-title">配色方案</h3>
          <el-radio-group v-model="uiControls.colorScheme" size="large">
            <el-radio label="gradient">涨跌渐变</el-radio>
            <el-radio label="heatmap">热力图</el-radio>
          </el-radio-group>
        </div>

        <el-divider />

        <div class="panel-section">
          <h3 class="section-title">视图控制</h3>
          <el-form label-position="top" size="large">
            <el-form-item label="视角角度">
              <el-slider v-model="uiControls.viewAngle" :min="0" :max="90" />
            </el-form-item>
            <el-form-item>
              <el-switch v-model="uiControls.autoRotate" active-text="自动旋转" />
            </el-form-item>
            <el-form-item>
              <el-switch v-model="uiControls.showGrid" active-text="显示网格" />
            </el-form-item>
          </el-form>
        </div>

        <el-divider />

        <div class="panel-section">
          <h3 class="section-title">时间轴动画</h3>
          <el-form label-position="top" size="large">
            <el-form-item label="播放速度（ms）">
              <el-input-number v-model="uiControls.playSpeed" :min="500" :max="3000" :step="100" />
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
              <span v-if="aiSource" class="ai-source-badge" :class="aiSource">
                {{ aiSource === 'claude' ? '🤖 Claude' : '📊 本地' }}
              </span>
            </h4>
            <el-button text @click="showAiPanel = false">
              <el-icon><Close /></el-icon>
            </el-button>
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
</style>
