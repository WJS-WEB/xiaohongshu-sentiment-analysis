<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { AlertTriangle, ArrowRight, CheckCircle2, ListTodo, MessageCircleMore, MonitorCheck, UploadCloud } from 'lucide-vue-next'
import PageHeader from '@/components/PageHeader.vue'
import MetricCard from '@/components/MetricCard.vue'
import TaskTable from '@/components/TaskTable.vue'
import { useTaskStore } from '@/stores/tasks'
import { taskApi } from '@/api/tasks'
import { useTaskAutoRefresh } from '@/composables/useTaskAutoRefresh'

const store = useTaskStore()
const router = useRouter()
const completionRate = computed(() => store.tasks.length ? Math.round(store.completedCount / store.tasks.length * 100) : 0)
const browserMessage = ref('正在检查浏览器环境')
useTaskAutoRefresh()

onMounted(async () => {
  try {
    browserMessage.value = (await taskApi.browserStatus()).message
  } catch (error) {
    browserMessage.value = error instanceof Error ? error.message : '浏览器状态检查失败'
  }
})
</script>

<template>
  <div class="page-stack">
    <PageHeader eyebrow="任务态势" title="舆情工作台" description="聚合任务进度与评论数据，快速进入分析流程。">
      <button class="secondary-button" @click="router.push('/reports')">查看报告 <ArrowRight :size="16" /></button>
    </PageHeader>
    <div v-if="store.error" class="demo-notice"><MonitorCheck :size="17" /><span>后端接口不可用：{{ store.error }}</span></div>
    <section class="metrics-grid">
      <MetricCard label="任务总数" :value="String(store.tasks.length)" meta="当前任务库" :icon="ListTodo" />
      <MetricCard label="评论总量" :value="store.totalComments.toLocaleString()" meta="已入库评论" :icon="MessageCircleMore" />
      <MetricCard label="任务完成率" :value="`${completionRate}%`" meta="按任务状态统计" tone="gold" :icon="CheckCircle2" />
      <MetricCard label="失败任务" :value="String(store.tasks.filter(item => item.status === 'failed').length)" meta="需要检查的数据任务" tone="red" :icon="AlertTriangle" />
    </section>
    <section class="dashboard-grid">
      <article class="panel task-panel">
        <div class="panel-header"><div><span class="eyebrow">RECENT TASKS</span><h3>最近任务</h3></div><button class="text-button" @click="router.push('/tasks')">查看全部 <ArrowRight :size="15" /></button></div>
        <TaskTable :tasks="store.tasks.slice(0, 4)" />
      </article>
      <aside class="quick-panel">
        <div class="panel-header"><div><span class="eyebrow">QUICK START</span><h3>快速发起</h3></div></div>
        <button class="quick-action primary" @click="router.push('/tasks?mode=scrape')"><span><MonitorCheck :size="20" /></span><div><strong>采集笔记评论</strong><p>输入小红书链接，创建采集任务</p></div><ArrowRight :size="17" /></button>
        <button class="quick-action" @click="router.push('/tasks?mode=import')"><span><UploadCloud :size="20" /></span><div><strong>导入 CSV 数据</strong><p>上传已有评论，直接开始规则分析</p></div><ArrowRight :size="17" /></button>
        <div class="browser-card"><div><MonitorCheck :size="19" /><strong>浏览器环境</strong></div><p>{{ browserMessage }}</p></div>
      </aside>
    </section>
  </div>
</template>
