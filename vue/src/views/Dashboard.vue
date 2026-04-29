<script setup>
import { ref, onMounted } from 'vue'
import { getSymbols, getETLRuns, checkHealth } from '../api'

const loading = ref(true)
const healthStatus = ref(null)
const symbols = ref([])
const recentTasks = ref([])
// 仪表盘统计值集中放在一个对象里，模板可以直接读取 stats.xxx。
const stats = ref({
  totalSymbols: 0,
  totalRecords: 0,
  successTasks: 0,
  failedTasks: 0
})

const loadDashboardData = async () => {
  loading.value = true
  try {
    // 健康检查：确认后端服务是否可访问。
    const health = await checkHealth()
    healthStatus.value = health

    // 获取符号列表：用于统计已采集的序列数量和总数据点数。
    const symbolsData = await getSymbols()
    symbols.value = symbolsData.symbols || []
    stats.value.totalSymbols = symbols.value.length
    stats.value.totalRecords = symbols.value.reduce((sum, s) => sum + (s.data_count || 0), 0)

    // 获取最近的 ETL 任务：展示最近的数据采集/清洗运行记录。
    const tasksData = await getETLRuns({ page_size: 10 })
    recentTasks.value = tasksData.results || []
    stats.value.successTasks = recentTasks.value.filter(t => t.status === 'success').length
    stats.value.failedTasks = recentTasks.value.filter(t => t.status === 'failed').length
  } catch (error) {
    console.error('加载数据失败:', error)
  } finally {
    loading.value = false
  }
}

const formatDate = (dateString) => {
  // 后端返回 ISO 时间字符串，前端统一格式化成本地可读时间。
  return new Date(dateString).toLocaleString('zh-CN')
}

const getStatusType = (status) => {
  const types = {
    'success': 'success',
    'failed': 'danger',
    'running': 'warning',
    'pending': 'info'
  }
  return types[status] || 'info'
}

onMounted(() => {
  // onMounted 在组件首次进入页面后执行，适合发起首屏数据请求。
  loadDashboardData()
})
</script>

<template>
  <div class="dashboard" v-loading="loading">
    <!-- 统计卡片 -->
    <el-row :gutter="24" class="stats-row">
      <el-col :span="6" v-for="(stat, index) in [
        { label: '数据系列', value: stats.totalSymbols, icon: 'DataAnalysis', color: '#409EFF', bg: '#ecf5ff' },
        { label: '数据记录', value: stats.totalRecords, icon: 'Document', color: '#67C23A', bg: '#f0f9eb' },
        { label: '成功任务', value: stats.successTasks, icon: 'SuccessFilled', color: '#67C23A', bg: '#f0f9eb' },
        { label: '失败任务', value: stats.failedTasks, icon: 'CircleCloseFilled', color: '#F56C6C', bg: '#fef0f0' }
      ]" :key="index">
        <el-card class="stat-card" shadow="hover">
          <div class="stat-content">
            <div class="icon-wrapper" :style="{ background: stat.bg, color: stat.color }">
              <el-icon size="24"><component :is="stat.icon" /></el-icon>
            </div>
            <div class="stat-info">
              <div class="stat-value">{{ stat.value }}</div>
              <div class="stat-label">{{ stat.label }}</div>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 数据列表 -->
    <el-row :gutter="24" class="content-row">
      <!-- 可用符号 -->
      <el-col :span="12">
        <el-card class="content-card" shadow="never">
          <template #header>
            <div class="card-header">
              <div class="header-title">
                <span class="header-decoration"></span>
                <span>可用数据系列</span>
              </div>
              <el-button type="primary" round size="small" @click="$router.push('/collect')">
                采集数据
              </el-button>
            </div>
          </template>

          <el-table :data="symbols.slice(0, 5)" style="width: 100%" stripe :header-cell-style="{ background: '#f8fafc', color: '#64748b' }">
            <el-table-column prop="symbol" label="符号 (Symbol)" width="150">
              <template #default="scope">
                <span class="symbol-text">{{ scope.row.symbol }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="name" label="名称 (Name)" />
            <el-table-column prop="data_count" label="记录数" width="110" align="right">
              <template #default="scope">
                <el-tag size="small" effect="plain" type="info">{{ scope.row.data_count || 0 }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="last_updated" label="更新时间" width="180">
              <template #default="scope">
                <span class="date-text">{{ scope.row.last_updated ? formatDate(scope.row.last_updated) : '-' }}</span>
              </template>
            </el-table-column>
          </el-table>

          <div v-if="symbols.length === 0" class="empty-state">
            <el-empty description="暂无数据，请先采集数据" :image-size="100">
              <el-button type="primary" @click="$router.push('/collect')">
                开始采集
              </el-button>
            </el-empty>
          </div>
        </el-card>
      </el-col>

      <!-- 最近任务 -->
      <el-col :span="12">
        <el-card class="content-card" shadow="never">
          <template #header>
            <div class="card-header">
              <div class="header-title">
                <span class="header-decoration decoration-blue"></span>
                <span>最近任务</span>
              </div>
            </div>
          </template>

          <el-table :data="recentTasks.slice(0, 5)" style="width: 100%" stripe :header-cell-style="{ background: '#f8fafc', color: '#64748b' }">
            <el-table-column prop="task_type" label="类型" width="100">
              <template #default="scope">
                <el-tag size="small" :type="scope.row.task_type === 'collect' ? '' : 'success'" effect="light">
                  {{ scope.row.task_type === 'collect' ? '采集' : '清洗' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="source_name" label="数据源" />
            <el-table-column prop="status" label="状态" width="100">
              <template #default="scope">
                <div class="status-indicator">
                  <span class="status-dot" :class="getStatusType(scope.row.status)"></span>
                  <span>{{ scope.row.status }}</span>
                </div>
              </template>
            </el-table-column>
            <el-table-column prop="start_time" label="开始时间" width="180">
              <template #default="scope">
                <span class="date-text">{{ formatDate(scope.row.start_time) }}</span>
              </template>
            </el-table-column>
          </el-table>

          <div v-if="recentTasks.length === 0" class="empty-state">
            <el-empty description="暂无任务记录" :image-size="100" />
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 系统状态 -->
    <el-row :gutter="24">
      <el-col :span="24">
        <el-card class="content-card" shadow="never">
          <template #header>
            <div class="card-header">
              <div class="header-title">
                <span class="header-decoration decoration-green"></span>
                <span>系统状态</span>
              </div>
            </div>
          </template>

          <div v-if="healthStatus" class="health-status">
            <el-descriptions :column="3" border class="custom-descriptions">
              <el-descriptions-item label="服务状态">
                <el-tag type="success" effect="dark" size="small">{{ healthStatus.ok ? '运行中' : '异常' }}</el-tag>
              </el-descriptions-item>
              <el-descriptions-item label="服务名称">
                <span class="info-text">{{ healthStatus.service }}</span>
              </el-descriptions-item>
              <el-descriptions-item label="消息">
                <span class="info-text">{{ healthStatus.message }}</span>
              </el-descriptions-item>
            </el-descriptions>
          </div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<style scoped>
.dashboard {
  min-height: calc(100vh - 140px);
}

.stats-row {
  margin-bottom: 24px;
}

.content-row {
  margin-bottom: 24px;
}

.stat-card {
  height: 100%;
  border: none;
  border-radius: 12px;
  transition: all 0.3s ease;
}

.stat-card:hover {
  transform: translateY(-4px);
  box-shadow: 0 12px 24px rgba(0, 0, 0, 0.08);
}

.stat-content {
  display: flex;
  align-items: center;
  gap: 20px;
}

.icon-wrapper {
  width: 56px;
  height: 56px;
  border-radius: 16px;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: transform 0.3s ease;
}

.stat-card:hover .icon-wrapper {
  transform: scale(1.1);
}

.stat-info {
  flex: 1;
}

.stat-value {
  font-size: 28px;
  font-weight: 700;
  color: #1e293b;
  line-height: 1.2;
  margin-bottom: 4px;
  font-family: 'Inter', sans-serif;
}

.stat-label {
  font-size: 13px;
  color: #64748b;
  font-weight: 500;
}

.content-card {
  border: none;
  border-radius: 12px;
  box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.02), 0 2px 4px -1px rgba(0, 0, 0, 0.02);
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.header-title {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 16px;
  font-weight: 600;
  color: #334155;
}

.header-decoration {
  width: 4px;
  height: 16px;
  background: linear-gradient(to bottom, #3b82f6, #2563eb);
  border-radius: 2px;
}

.decoration-blue {
  background: linear-gradient(to bottom, #6366f1, #4f46e5);
}

.decoration-green {
  background: linear-gradient(to bottom, #10b981, #059669);
}

.symbol-text {
  font-weight: 600;
  color: #334155;
}

.date-text {
  color: #94a3b8;
  font-size: 13px;
}

.status-indicator {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
}

.status-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
}

.status-dot.success { background-color: #10b981; box-shadow: 0 0 0 2px #d1fae5; }
.status-dot.danger { background-color: #ef4444; box-shadow: 0 0 0 2px #fee2e2; }
.status-dot.warning { background-color: #f59e0b; box-shadow: 0 0 0 2px #fef3c7; }
.status-dot.info { background-color: #94a3b8; box-shadow: 0 0 0 2px #f1f5f9; }

.empty-state {
  padding: 40px 0;
  text-align: center;
}

.health-status {
  padding: 10px 0;
}

.info-text {
  color: #475569;
  font-weight: 500;
}

:deep(.el-card__header) {
  padding: 16px 24px;
  border-bottom: 1px solid #f1f5f9;
}

:deep(.el-table th.el-table__cell) {
  font-weight: 600;
}
</style>
