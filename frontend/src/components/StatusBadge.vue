<script setup lang="ts">
import { computed } from 'vue'
import type { TaskStatus } from '@/types'

const props = defineProps<{ status: TaskStatus }>()
const labels: Record<TaskStatus, string> = { pending: '等待中', waiting_login: '等待登录', scraping: '采集中', analyzing: '分析中', reporting: '生成报告', completed: '已完成', failed: '失败', cancelled: '已取消' }
const label = computed(() => labels[props.status])
</script>

<template><span :class="['status-badge', `status-${status}`]"><i />{{ label }}</span></template>
