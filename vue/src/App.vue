<script setup>
import { useRoute } from 'vue-router'

const route = useRoute()

const menuItems = [
  { path: '/dashboard', icon: 'DataAnalysis', title: '数据概览 (Dashboard)' },
  { path: '/collect', icon: 'Download', title: '数据采集 (Collect)' },
  { path: '/visualization', icon: 'TrendCharts', title: '数据可视化 (Visualization)' },
  { path: '/analysis', icon: 'Grid', title: '相关性分析 (Analysis)' },
  { path: '/models', icon: 'Setting', title: '模型训练 (Models)' },
  { path: '/export', icon: 'DocumentCopy', title: '数据导出 (Export)' }
]
</script>

<template>
  <el-container class="layout-container">
    <!-- 侧边导航 -->
    <el-aside width="240px" class="sidebar">
      <div class="logo">
        <h2>FinLab</h2>
        <p>金融数据分析系统</p>
      </div>
      
      <el-menu
        :default-active="route.path"
        class="el-menu-vertical"
        router
        background-color="#304156"
        text-color="#bfcbd9"
        active-text-color="#409EFF"
      >
        <el-menu-item
          v-for="item in menuItems"
          :key="item.path"
          :index="item.path"
        >
          <el-icon><component :is="item.icon" /></el-icon>
          <span>{{ item.title }}</span>
        </el-menu-item>
      </el-menu>
    </el-aside>

    <!-- 主内容区 -->
    <el-container>
      <el-header class="header">
        <div class="header-content">
          <h3>{{ route.meta.title || 'FinLab' }}</h3>
          <div class="header-right">
            <el-tag type="success">后端已连接</el-tag>
          </div>
        </div>
      </el-header>

      <el-main class="main-content">
        <router-view v-slot="{ Component }">
          <transition name="fade" mode="out-in">
            <component :is="Component" />
          </transition>
        </router-view>
      </el-main>
    </el-container>
  </el-container>
</template>

<style scoped>
.layout-container {
  height: 100vh;
  width: 100vw;
  overflow: hidden;
}

.sidebar {
  background-color: #304156;
  overflow-x: hidden;
  overflow-y: auto;
}

.logo {
  padding: 20px;
  text-align: center;
  color: #fff;
  border-bottom: 1px solid rgba(255, 255, 255, 0.1);
}

.logo h2 {
  margin: 0 0 5px 0;
  font-size: 24px;
  font-weight: bold;
}

.logo p {
  margin: 0;
  font-size: 12px;
  color: #bfcbd9;
}

.el-menu-vertical {
  border: none;
}

.header {
  background-color: #fff;
  box-shadow: 0 1px 4px rgba(0, 21, 41, 0.08);
  display: flex;
  align-items: center;
  padding: 0 20px;
  height: 60px;
}

.header-content {
  width: 100%;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.header h3 {
  margin: 0;
  font-size: 18px;
  color: #303133;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 10px;
}

.main-content {
  background-color: #f0f2f5;
  padding: 20px;
  overflow-y: auto;
  height: calc(100vh - 60px);
}

/* 路由过渡动画 */
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.3s;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}
</style>
