<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Bell, ClipboardList, FileText, LayoutDashboard, Menu, Search, Sparkles, X } from 'lucide-vue-next'

const route = useRoute()
const router = useRouter()
const mobileOpen = ref(false)

const navigation = [
  { label: '工作台', path: '/', icon: LayoutDashboard },
  { label: '任务中心', path: '/tasks', icon: ClipboardList },
  { label: '报告中心', path: '/reports', icon: FileText },
]

const pageTitle = computed(() => {
  if (route.name === 'task-detail') return '任务详情'
  if (route.name === 'analysis') return '分析看板'
  if (route.name === 'comments') return '评论数据'
  return navigation.find((item) => item.path === route.path)?.label || '舆情工作台'
})

const go = (path: string) => {
  mobileOpen.value = false
  router.push(path)
}
</script>

<template>
  <div class="app-shell">
    <aside class="sidebar" :class="{ 'is-open': mobileOpen }">
      <div class="brand">
        <div class="brand-mark"><Sparkles :size="18" /></div>
        <div><strong>观微</strong><span>舆情分析台</span></div>
        <button class="mobile-close" aria-label="关闭菜单" @click="mobileOpen = false"><X :size="20" /></button>
      </div>
      <nav class="nav-list" aria-label="主导航">
        <button v-for="item in navigation" :key="item.path" :class="['nav-item', { active: route.path === item.path || (item.path === '/tasks' && route.path.startsWith('/tasks/') && !route.path.includes('/analysis') && !route.path.includes('/comments')) }]" @click="go(item.path)">
          <component :is="item.icon" :size="18" />
          <span>{{ item.label }}</span>
        </button>
      </nav>
      <div class="sidebar-insight">
        <span class="eyebrow">今日洞察</span>
        <strong>负面声量下降 6.8%</strong>
        <p>“轻薄、不搓泥”成为本周增长最快的正向标签。</p>
      </div>
      <div class="profile"><div class="avatar">研</div><div><strong>研究工作区</strong><span>本地数据环境</span></div><span class="online-dot" /></div>
    </aside>
    <div v-if="mobileOpen" class="scrim" @click="mobileOpen = false" />
    <main class="main-area">
      <header class="topbar">
        <button class="icon-button menu-button" aria-label="打开菜单" @click="mobileOpen = true"><Menu :size="20" /></button>
        <div><span class="topbar-kicker">XIAOHONGSHU INTELLIGENCE</span><h1>{{ pageTitle }}</h1></div>
        <div class="topbar-actions">
          <label class="global-search"><Search :size="17" /><input aria-label="全局搜索" placeholder="搜索任务、评论或报告" /></label>
          <button class="icon-button" aria-label="通知"><Bell :size="19" /><span class="notification-dot" /></button>
          <button class="primary-button" @click="go('/tasks')">新建任务</button>
        </div>
      </header>
      <div class="page-container"><router-view /></div>
    </main>
  </div>
</template>
