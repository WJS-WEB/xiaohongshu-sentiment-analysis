<script setup lang="ts">
import { Download, FileCheck2, FileSpreadsheet, RefreshCw } from 'lucide-vue-next'
import { ElMessage } from 'element-plus'
import PageHeader from '@/components/PageHeader.vue'
import StatusBadge from '@/components/StatusBadge.vue'
import { taskApi } from '@/api/tasks'
import { useTaskAutoRefresh } from '@/composables/useTaskAutoRefresh'
import { useTaskStore } from '@/stores/tasks'

const store = useTaskStore()
const { refresh } = useTaskAutoRefresh()
const regenerate = async (id: string) => {
  try {
    await taskApi.regenerateReport(id)
    ElMessage.success('报告生成完成')
    await refresh()
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : '报告生成失败')
  }
}
</script>

<template>
  <div class="page-stack">
    <PageHeader eyebrow="REPORT LIBRARY" title="报告中心" description="集中管理分析报告与结构化评论数据。" />
    <div v-if="store.error" class="error-card">{{ store.error }}</div>
    <section class="report-grid">
      <article v-for="task in store.tasks.filter(item => item.status === 'completed')" :key="task.id" class="report-card">
        <div class="report-top"><span class="report-icon"><FileCheck2 :size="24" /></span><StatusBadge :status="task.status" /></div><div><span class="eyebrow">{{ task.id }}</span><h3>{{ task.sourceName }}</h3><p>{{ task.commentCount.toLocaleString() }} 条评论 · 更新于 {{ task.updatedAt }}</p></div>
        <div class="artifact-row"><div><FileCheck2 :size="18" /><span><strong>舆情分析报告</strong><small>PDF · 自动排版</small></span></div><a :href="taskApi.reportUrl(task.id)" aria-label="下载 PDF"><Download :size="17" /></a></div>
        <div class="artifact-row"><div><FileSpreadsheet :size="18" /><span><strong>评论数据明细</strong><small>CSV · UTF-8</small></span></div><a :href="taskApi.exportCsvUrl(task.id)" aria-label="下载 CSV"><Download :size="17" /></a></div>
        <button class="secondary-button full-button" @click="regenerate(task.id)"><RefreshCw :size="16" />重新生成报告</button>
      </article>
    </section>
  </div>
</template>
