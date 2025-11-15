<script setup>
import { ref, onMounted } from 'vue'
import { getSymbols, getETLRuns, checkHealth } from '../api'

const loading = ref(true)
const healthStatus = ref(null)
const symbols = ref([])
const recentTasks = ref([])
const stats = ref({
  totalSymbols: 0,
  totalRecords: 0,
  successTasks: 0,
  failedTasks: 0
})

const loadDashboardData = async () => {
  loading.value = true
  try {
    // 健康检查
    const health = await checkHealth()
    healthStatus.value = health

    // 获取符号列表
    const symbolsData = await getSymbols()
    symbols.value = symbolsData.symbols || []
    stats.value.totalSymbols = symbols.value.length
    stats.value.totalRecords = symbols.value.reduce((sum, s) => sum + (s.data_count || 0), 0)

    // 获取最近的ETL任务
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
  loadDashboardData()
})
</script>

<template>
  <div class="dashboard" v-loading="loading">
    <!-- 统计卡片 -->
    <el-row :gutter="20" class="stats-row">
      <el-col :span="6">
        <el-card class="stat-card">
          <div class="stat-content">
            <el-icon size="32" color="#409EFF"><DataAnalysis /></el-icon>
            <div class="stat-info">
              <div class="stat-value">{{ stats.totalSymbols }}</div>
              <div class="stat-label">数据系列</div>
            </div>
          </div>
        </el-card>
      </el-col>

      <el-col :span="6">
        <el-card class="stat-card">
          <div class="stat-content">
            <el-icon size="32" color="#67C23A"><Document /></el-icon>
            <div class="stat-info">
              <div class="stat-value">{{ stats.totalRecords }}</div>
              <div class="stat-label">数据记录</div>
            </div>
          </div>
        </el-card>
      </el-col>

      <el-col :span="6">
        <el-card class="stat-card">
          <div class="stat-content">
            <el-icon size="32" color="#67C23A"><SuccessFilled /></el-icon>
            <div class="stat-info">
              <div class="stat-value">{{ stats.successTasks }}</div>
              <div class="stat-label">成功任务</div>
            </div>
          </div>
        </el-card>
      </el-col>

      <el-col :span="6">
        <el-card class="stat-card">
          <div class="stat-content">
            <el-icon size="32" color="#F56C6C"><CircleCloseFilled /></el-icon>
            <div class="stat-info">
              <div class="stat-value">{{ stats.failedTasks }}</div>
              <div class="stat-label">失败任务</div>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 数据列表 -->
    <el-row :gutter="20" class="content-row">
      <!-- 可用符号 -->
      <el-col :span="12">
        <el-card>
          <template #header>
            <div class="card-header">
              <span>可用数据系列</span>
              <el-button type="primary" size="small" @click="$router.push('/collect')">
                采集数据
              </el-button>
            </div>
          </template>

          <el-table :data="symbols.slice(0, 5)" style="width: 100%">
            <el-table-column prop="symbol" label="符号 (Symbol)" width="150" />
            <el-table-column prop="name" label="名称 (Name)" />
            <el-table-column prop="data_count" label="记录数 (Count)" width="110" align="right" />
            <el-table-column prop="last_updated" label="更新时间 (Updated)" width="180">
              <template #default="scope">
                {{ scope.row.last_updated ? formatDate(scope.row.last_updated) : '-' }}
              </template>
            </el-table-column>
          </el-table>

          <div v-if="symbols.length === 0" class="empty-state">
            <el-empty description="暂无数据，请先采集数据">
              <el-button type="primary" @click="$router.push('/collect')">
                开始采集
              </el-button>
            </el-empty>
          </div>
        </el-card>
      </el-col>

      <!-- 最近任务 -->
      <el-col :span="12">
        <el-card>
          <template #header>
            <div class="card-header">
              <span>最近任务</span>
            </div>
          </template>

          <el-table :data="recentTasks.slice(0, 5)" style="width: 100%">
            <el-table-column prop="task_type" label="类型 (Type)" width="100">
              <template #default="scope">
                <el-tag size="small">{{ scope.row.task_type === 'collect' ? '采集' : '清洗' }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="source_name" label="数据源 (Source)" />
            <el-table-column prop="records_processed" label="记录数 (Records)" width="120" align="right" />
            <el-table-column prop="status" label="状态 (Status)" width="100">
              <template #default="scope">
                <el-tag :type="getStatusType(scope.row.status)" size="small">
                  {{ scope.row.status }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="start_time" label="开始时间 (Start Time)" width="180">
              <template #default="scope">
                {{ formatDate(scope.row.start_time) }}
              </template>
            </el-table-column>
          </el-table>

          <div v-if="recentTasks.length === 0" class="empty-state">
            <el-empty description="暂无任务记录" />
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 系统状态 -->
    <el-row :gutter="20">
      <el-col :span="24">
        <el-card>
          <template #header>
            <div class="card-header">
              <span>系统状态</span>
            </div>
          </template>

          <div v-if="healthStatus" class="health-status">
            <el-descriptions :column="3" border>
              <el-descriptions-item label="服务状态">
                <el-tag type="success">{{ healthStatus.ok ? '运行中' : '异常' }}</el-tag>
              </el-descriptions-item>
              <el-descriptions-item label="服务名称">
                {{ healthStatus.service }}
              </el-descriptions-item>
              <el-descriptions-item label="消息">
                {{ healthStatus.message }}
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
  min-height: calc(100vh - 120px);
}

.stats-row {
  margin-bottom: 20px;
}

.content-row {
  margin-bottom: 20px;
}

.stat-card {
  height: 100%;
}

.stat-content {
  display: flex;
  align-items: center;
  gap: 16px;
}

.stat-info {
  flex: 1;
}

.stat-value {
  font-size: 28px;
  font-weight: bold;
  color: #303133;
  line-height: 1;
  margin-bottom: 8px;
}

.stat-label {
  font-size: 14px;
  color: #909399;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.empty-state {
  padding: 20px;
  text-align: center;
}

.health-status {
  padding: 10px 0;
}
</style>
