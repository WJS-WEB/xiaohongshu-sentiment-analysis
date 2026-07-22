<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { AlertCircle, Download, Search, ThumbsUp } from 'lucide-vue-next'
import PageHeader from '@/components/PageHeader.vue'
import { taskApi } from '@/api/tasks'
import type { CommentItem } from '@/types'

const route = useRoute()
const taskId = String(route.params.id)
const comments = ref<CommentItem[]>([])
const error = ref('')
const keyword = ref('')
const sentiment = ref('all')
const sort = ref('likes')

const filtered = computed(() => comments.value.filter((item) => {
  const matches = !keyword.value || `${item.username}${item.content}`.includes(keyword.value)
  return matches && (sentiment.value === 'all' || item.sentiment === sentiment.value)
}).sort((a, b) => sort.value === 'likes' ? b.likeCount - a.likeCount : b.id - a.id))

onMounted(async () => {
  try { comments.value = await taskApi.comments(taskId) } catch (loadError) { error.value = loadError instanceof Error ? loadError.message : '评论加载失败' }
})
</script>

<template>
  <div class="page-stack">
    <PageHeader eyebrow="COMMENT EXPLORER" title="评论数据" description="搜索、筛选并核查评论原文，定位高互动观点与潜在风险表达。"><a class="primary-button" :href="taskApi.exportCsvUrl(taskId)"><Download :size="16" />下载 CSV</a></PageHeader>
    <div v-if="error" class="error-card"><AlertCircle :size="21" /><div><strong>无法加载评论</strong><p>{{ error }}</p></div></div>
    <section class="panel comment-panel">
      <div class="comment-toolbar"><label class="filter-search large"><Search :size="17" /><input v-model="keyword" placeholder="搜索用户名或评论内容" /></label><select v-model="sentiment"><option value="all">全部情感</option><option value="positive">正面</option><option value="neutral">中性</option><option value="negative">负面</option></select><select v-model="sort"><option value="likes">点赞优先</option><option value="latest">最新优先</option></select><span>共 {{ filtered.length }} 条</span></div>
      <div class="comment-list"><article v-for="comment in filtered" :key="comment.id" class="comment-item"><div class="comment-avatar">{{ comment.username.slice(0, 1) }}</div><div class="comment-content"><div><strong>{{ comment.username }}</strong><span>{{ comment.publishedAtText }}</span></div><p>{{ comment.content }}</p><footer><span :class="['sentiment-label', comment.sentiment]">{{ comment.sentiment === 'positive' ? '正面' : comment.sentiment === 'negative' ? '负面' : '中性' }}</span><span><ThumbsUp :size="14" />{{ comment.likeCount }}</span></footer></div></article></div>
      <div v-if="!filtered.length" class="empty-state">没有找到符合条件的评论</div>
    </section>
  </div>
</template>
