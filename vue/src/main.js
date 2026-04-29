import './assets/main.css'

import { createApp } from 'vue'
import App from './App.vue'
import router from './router'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'

// 前端入口文件：浏览器加载 index.html 后，Vite 会从这里启动 Vue 应用。
const app = createApp(App)

// 注册所有 Element Plus 图标。
// 这样 App.vue 里可以通过字符串动态渲染图标，例如 <component :is="item.icon" />。
for (const [key, component] of Object.entries(ElementPlusIconsVue)) {
  app.component(key, component)
}

// 挂载路由和 UI 组件库，最后把整个应用渲染到 index.html 的 #app 节点上。
app.use(router)
app.use(ElementPlus)
app.mount('#app')
