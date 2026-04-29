import { createRouter, createWebHistory } from 'vue-router'

// routes 是“地址 -> 页面组件”的映射表。
// 例如访问 /collect 时，Vue Router 会加载 views/DataCollect.vue。
const routes = [
  {
    path: '/',
    name: 'Home',
    redirect: '/dashboard'
  },
  {
    path: '/dashboard',
    name: 'Dashboard',
    component: () => import('../views/Dashboard.vue'),
    meta: { title: '数据概览 (Dashboard)' }
  },
  {
    path: '/collect',
    name: 'DataCollect',
    component: () => import('../views/DataCollect.vue'),
    meta: { title: '数据采集 (Collect)' }
  },
  {
    path: '/visualization',
    name: 'Visualization',
    component: () => import('../views/Visualization.vue'),
    meta: { title: '数据可视化 (Visualization)' }
  },
  {
    path: '/analysis',
    name: 'Analysis',
    component: () => import('../views/Analysis.vue'),
    meta: { title: '相关性分析 (Analysis)' }
  },
  {
    path: '/models',
    name: 'Models',
    component: () => import('../views/Models.vue'),
    meta: { title: '模型训练 (Models)' }
  },
  {
    path: '/export',
    name: 'Export',
    component: () => import('../views/Export.vue'),
    meta: { title: '数据导出 (Export)' }
  },
  {
    path: '/cube',
    name: 'DataCube',
    component: () => import('../views/DataCube.vue'),
    meta: { title: '3D数据魔方 (Cube)' }
  },
  {
    path: '/decision-flow',
    name: 'DecisionFlow',
    component: () => import('../views/DecisionFlow.vue'),
    meta: { title: 'AI决策流 (Neural)' }
  },
  {
    path: '/backtest',
    name: 'Backtest',
    component: () => import('../views/Backtest.vue'),
    meta: { title: '策略回测 (Backtest)' }
  }
]

const router = createRouter({
  // createWebHistory 使用浏览器正常路径，不带 #。
  // 生产部署时 Nginx 需要把前端路径回退到 index.html。
  history: createWebHistory(),
  routes
})

// 路由守卫 - 设置页面标题
router.beforeEach((to, from, next) => {
  // 每次切换页面时，根据路由 meta.title 更新浏览器标签页标题。
  if (to.meta.title) {
    document.title = `${to.meta.title} - FinLab`
  }
  next()
})

export default router
