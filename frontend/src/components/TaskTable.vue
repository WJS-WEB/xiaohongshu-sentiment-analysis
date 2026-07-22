<script setup lang="ts">
import { ArrowUpRight, FileSpreadsheet, Link2 } from 'lucide-vue-next'
import { useRouter } from 'vue-router'
import type { TaskSummary } from '@/types'
import StatusBadge from './StatusBadge.vue'

defineProps<{ tasks: TaskSummary[] }>()
const router = useRouter()
</script>

<template>
  <div class="data-table-wrap">
    <table class="data-table">
      <thead><tr><th>任务来源</th><th>状态</th><th>评论量</th><th>进度</th><th>更新时间</th><th /></tr></thead>
      <tbody>
        <tr v-for="task in tasks" :key="task.id">
          <td><div class="task-name"><span class="source-icon"><component :is="task.sourceType === 'scrape' ? Link2 : FileSpreadsheet" :size="17" /></span><div><strong>{{ task.sourceName }}</strong><span>{{ task.id }}</span></div></div></td>
          <td><StatusBadge :status="task.status" /></td>
          <td class="numeric">{{ task.commentCount.toLocaleString() }}</td>
          <td><div class="progress-cell"><div class="progress-track"><i :style="{ width: `${task.progress}%` }" /></div><span>{{ task.progress }}%</span></div></td>
          <td class="muted-cell">{{ task.updatedAt }}</td>
          <td><button class="table-action" aria-label="查看详情" @click="router.push(`/tasks/${task.id}`)"><ArrowUpRight :size="17" /></button></td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
