<script setup>
import { useRoute } from 'vue-router'

const route = useRoute()

// 按功能深浅递进排序：基础 → 分析 → sklearn模型 → 高级可视化 → PyTorch AI → 回测 → 导出
// 新增页面时，通常需要同时改这里和 router/index.js。
const menuItems = [
  { path: '/dashboard', icon: 'DataAnalysis', title: '数据概览 (Dashboard)' },
  { path: '/collect', icon: 'Download', title: '数据采集 (Collect)' },
  { path: '/visualization', icon: 'TrendCharts', title: '数据可视化 (Visualization)' },
  { path: '/analysis', icon: 'Grid', title: '相关性分析 (Analysis)' },
  { path: '/models', icon: 'Setting', title: '模型训练 (Models)' },
  { path: '/cube', icon: 'Box', title: '3D数据魔方 (Cube)' },
  { path: '/decision-flow', icon: 'MagicStick', title: 'AI决策流 (Neural)' },
  { path: '/backtest', icon: 'Timer', title: '策略回测 (Backtest)' },
  { path: '/export', icon: 'DocumentCopy', title: '数据导出 (Export)' }
]
</script>

<template>
  <el-container class="layout-container">
    <!-- 侧边导航 -->
    <el-aside width="260px" class="sidebar">
      <div class="logo">
        <div class="logo-icon">
          <el-icon :size="24"><TrendCharts /></el-icon>
        </div>
        <div class="logo-text">
          <h2>FinLab</h2>
          <p>Financial Intelligence</p>
        </div>
      </div>
      
      <!-- router 属性表示点击菜单项时直接跳转到 item.path -->
      <el-menu
        :default-active="route.path"
        class="el-menu-vertical"
        router
        :collapse-transition="false"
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
    <el-container class="main-wrapper">
      <el-header class="header">
        <div class="header-content">
          <div class="header-left">
            <div class="page-title">{{ route.meta.title || 'FinLab' }}</div>
            <el-breadcrumb separator="/">
              <el-breadcrumb-item :to="{ path: '/' }">首页</el-breadcrumb-item>
              <el-breadcrumb-item>{{ route.meta.title || '当前页面' }}</el-breadcrumb-item>
            </el-breadcrumb>
          </div>
          <div class="header-right">
            <el-tag effect="dark" type="success" round class="status-tag">
              <el-icon><Connection /></el-icon>
              <span>System Online</span>
            </el-tag>
            <el-avatar :size="36" class="user-avatar">Admin</el-avatar>
          </div>
        </div>
      </el-header>

      <el-main class="main-content">
        <router-view v-slot="{ Component }">
          <!-- 当前路由匹配到的页面组件会渲染在这里 -->
          <transition name="fade-slide" mode="out-in">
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
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, 'Open Sans', 'Helvetica Neue', sans-serif;
}

.sidebar {
  background: linear-gradient(180deg, #0f172a 0%, #1e293b 100%);
  color: white;
  border-right: 1px solid rgba(255, 255, 255, 0.05);
  display: flex;
  flex-direction: column;
  box-shadow: 4px 0 24px rgba(0, 0, 0, 0.1);
  z-index: 10;
}

.logo {
  padding: 32px 24px;
  display: flex;
  align-items: center;
  gap: 12px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
}

.logo-icon {
  width: 40px;
  height: 40px;
  background: linear-gradient(135deg, #3b82f6 0%, #2563eb 100%);
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: white;
  box-shadow: 0 4px 12px rgba(37, 99, 235, 0.3);
}

.logo-text h2 {
  margin: 0;
  font-size: 20px;
  font-weight: 700;
  letter-spacing: -0.5px;
  background: linear-gradient(to right, #fff, #94a3b8);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
}

.logo-text p {
  margin: 2px 0 0 0;
  font-size: 11px;
  color: #64748b;
  text-transform: uppercase;
  letter-spacing: 1px;
  font-weight: 600;
}

.el-menu-vertical {
  border: none;
  background: transparent;
  padding: 16px;
  flex: 1;
}

:deep(.el-menu-item) {
  height: 50px;
  line-height: 50px;
  margin-bottom: 4px;
  border-radius: 8px;
  color: #94a3b8;
  font-weight: 500;
  border: 1px solid transparent;
  transition: all 0.3s ease;
}

:deep(.el-menu-item:hover) {
  background-color: rgba(255, 255, 255, 0.03);
  color: #fff;
}

:deep(.el-menu-item.is-active) {
  background: linear-gradient(90deg, rgba(59, 130, 246, 0.15) 0%, rgba(59, 130, 246, 0.05) 100%);
  color: #60a5fa;
  border: 1px solid rgba(59, 130, 246, 0.2);
  box-shadow: 0 0 12px rgba(59, 130, 246, 0.1);
}

:deep(.el-menu-item .el-icon) {
  margin-right: 12px;
  font-size: 18px;
}

.main-wrapper {
  background-color: #f8fafc;
  position: relative;
}

.header {
  background: rgba(255, 255, 255, 0.85);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border-bottom: 1px solid rgba(226, 232, 240, 0.6);
  height: 72px;
  padding: 0 32px;
  position: sticky;
  top: 0;
  z-index: 9;
}

.header-content {
  height: 100%;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.header-left {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.page-title {
  font-size: 18px;
  font-weight: 700;
  color: #1e293b;
  letter-spacing: -0.5px;
}

:deep(.el-breadcrumb__inner) {
  font-size: 12px;
  color: #64748b;
}

:deep(.el-breadcrumb__item:last-child .el-breadcrumb__inner) {
  color: #3b82f6;
  font-weight: 500;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 24px;
}

.status-tag {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 0 12px;
  height: 32px;
  background: #ecfdf5;
  border-color: #a7f3d0;
  color: #059669;
}

.user-avatar {
  background: linear-gradient(135deg, #f59e0b 0%, #ea580c 100%);
  border: 2px solid #fff;
  box-shadow: 0 2px 8px rgba(234, 88, 12, 0.2);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition: transform 0.2s;
}

.user-avatar:hover {
  transform: scale(1.05);
}

.main-content {
  padding: 32px;
  overflow-y: overlay;
  scroll-behavior: smooth;
}

/* Custom Scrollbar */
::-webkit-scrollbar {
  width: 6px;
  height: 6px;
}

::-webkit-scrollbar-track {
  background: transparent;
}

::-webkit-scrollbar-thumb {
  background: #cbd5e1;
  border-radius: 3px;
}

::-webkit-scrollbar-thumb:hover {
  background: #94a3b8;
}

/* Route Transitions */
.fade-slide-enter-active,
.fade-slide-leave-active {
  transition: all 0.4s cubic-bezier(0.16, 1, 0.3, 1);
}

.fade-slide-enter-from {
  opacity: 0;
  transform: translateY(10px) scale(0.98);
}

.fade-slide-leave-to {
  opacity: 0;
  transform: translateY(-10px) scale(0.98);
}
</style>

<style>
/* Global Overrides for High-End Look */
body {
  margin: 0;
  padding: 0;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
}

/* Cards */
.el-card {
  border-radius: 12px !important;
  border: 1px solid rgba(226, 232, 240, 0.8) !important;
  box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.02), 0 2px 4px -1px rgba(0, 0, 0, 0.02) !important;
}

.el-card__header {
  padding: 16px 24px !important;
  border-bottom: 1px solid rgba(226, 232, 240, 0.8) !important;
}

.el-card__body {
  padding: 24px !important;
}

/* Buttons */
.el-button {
  border-radius: 8px !important;
  font-weight: 500 !important;
  transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1) !important;
}

.el-button:not(.is-circle):not(.is-round) {
  padding: 8px 20px !important;
}

.el-button--primary {
  background: linear-gradient(135deg, #3b82f6 0%, #2563eb 100%) !important;
  border: none !important;
  box-shadow: 0 4px 12px rgba(37, 99, 235, 0.2) !important;
}

.el-button--primary:hover {
  transform: translateY(-1px) !important;
  box-shadow: 0 6px 16px rgba(37, 99, 235, 0.3) !important;
}

.el-button--success {
  background: linear-gradient(135deg, #10b981 0%, #059669 100%) !important;
  border: none !important;
  box-shadow: 0 4px 12px rgba(5, 150, 105, 0.2) !important;
}

/* Inputs */
.el-input__wrapper {
  border-radius: 8px !important;
  box-shadow: 0 0 0 1px #e2e8f0 inset !important;
  padding: 4px 12px !important;
}

.el-input__wrapper.is-focus {
  box-shadow: 0 0 0 2px rgba(59, 130, 246, 0.2) inset, 0 0 0 1px #3b82f6 inset !important;
}

/* Tables */
.el-table {
  --el-table-header-bg-color: #f8fafc !important;
  --el-table-row-hover-bg-color: #f1f5f9 !important;
  border-radius: 8px !important;
  overflow: hidden !important;
}

.el-table th.el-table__cell {
  font-weight: 600 !important;
  color: #475569 !important;
}

/* Tags */
.el-tag {
  border-radius: 6px !important;
  border-width: 1px !important;
}
</style>
