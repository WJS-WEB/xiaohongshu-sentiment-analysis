<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { FileUp, Link2, Plus, Search } from 'lucide-vue-next'
import PageHeader from '@/components/PageHeader.vue'
import TaskTable from '@/components/TaskTable.vue'
import { taskApi } from '@/api/tasks'
import { useTaskAutoRefresh } from '@/composables/useTaskAutoRefresh'
import { useTaskStore } from '@/stores/tasks'

const store = useTaskStore()
const route = useRoute()
const mode = ref<'scrape' | 'import'>(route.query.mode === 'import' ? 'import' : 'scrape')
const noteUrl = ref('')
const maxComments = ref(500)
const file = ref<File>()
const keyword = ref('')
const status = ref('all')
const submitting = ref(false)
const { refresh } = useTaskAutoRefresh()

const filteredTasks = computed(() => store.tasks.filter((task) => {
  const matchesKeyword = !keyword.value || `${task.sourceName}${task.id}`.toLowerCase().includes(keyword.value.toLowerCase())
  return matchesKeyword && (status.value === 'all' || task.status === status.value)
}))

const submit = async () => {
  if (mode.value === 'scrape' && !/^https?:\/\/(?:[^/]+\.)?xiaohongshu\.com\/(explore|discovery\/item)\//i.test(noteUrl.value)) return ElMessage.warning('请输入有效的小红书笔记链接')
  if (mode.value === 'import' && !file.value) return ElMessage.warning('请选择 CSV 文件')
  if (file.value && file.value.size > 10 * 1024 * 1024) return ElMessage.warning('CSV 文件不能超过 10 MB')
  submitting.value = true
  try {
    if (mode.value === 'scrape') await taskApi.createScrape({ noteUrl: noteUrl.value, maxComments: maxComments.value })
    else await taskApi.importCsv(file.value!)
    ElMessage.success('任务创建成功')
    await refresh()
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : '任务创建失败')
  } finally {
    submitting.value = false
  }
}

const chooseFile = (event: Event) => {
  const selected = (event.target as HTMLInputElement).files?.[0]
  if (selected && !selected.name.toLowerCase().endsWith('.csv')) return ElMessage.warning('仅支持 CSV 文件')
  file.value = selected
}

</script>

<template>
  <div class="page-stack">
    <PageHeader eyebrow="TASK OPERATIONS" title="任务中心" description="创建采集或导入任务，并持续跟踪处理进度。" />
    <section class="create-task-panel">
      <div class="mode-tabs"><button :class="{ active: mode === 'scrape' }" @click="mode = 'scrape'"><Link2 :size="17" />链接采集</button><button :class="{ active: mode === 'import' }" @click="mode = 'import'"><FileUp :size="17" />CSV 导入</button></div>
      <div v-if="mode === 'scrape'" class="task-form-grid"><label class="field wide"><span>小红书笔记链接</span><input v-model="noteUrl" placeholder="https://www.xiaohongshu.com/explore/..." /></label><label class="field"><span>最大评论数</span><input v-model.number="maxComments" type="number" min="1" max="5000" /></label><button class="primary-button form-submit" :disabled="submitting" @click="submit"><Plus :size="17" />{{ submitting ? '创建中' : '创建任务' }}</button></div>
      <div v-else class="upload-row"><label class="upload-zone"><input type="file" accept=".csv,text/csv" @change="chooseFile" /><FileUp :size="22" /><span>{{ file?.name || '点击选择 UTF-8 CSV 文件' }}</span><small>不能超过 10 MB，需包含用户名、评论内容、发布时间和点赞数字段</small></label><button class="primary-button" :disabled="submitting" @click="submit"><Plus :size="17" />{{ submitting ? '上传中' : '导入并分析' }}</button></div>
    </section>
    <div v-if="store.error" class="error-card">{{ store.error }}</div>
    <section class="panel">
      <div class="panel-header filters-header"><div><span class="eyebrow">TASK ARCHIVE</span><h3>全部任务</h3></div><div class="filters"><label class="filter-search"><Search :size="16" /><input v-model="keyword" placeholder="搜索任务" /></label><select v-model="status"><option value="all">全部状态</option><option value="completed">已完成</option><option value="analyzing">分析中</option><option value="waiting_login">等待登录</option><option value="failed">失败</option></select></div></div>
      <TaskTable :tasks="filteredTasks" />
    </section>
  </div>
</template>
