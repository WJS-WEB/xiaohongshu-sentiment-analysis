import { defineStore } from 'pinia'
import { taskApi } from '@/api/tasks'
import type { TaskSummary } from '@/types'

export const useTaskStore = defineStore('tasks', {
  state: () => ({
    tasks: [] as TaskSummary[],
    loading: false,
    error: '',
  }),
  getters: {
    completedCount: (state) => state.tasks.filter((task) => task.status === 'completed').length,
    totalComments: (state) => state.tasks.reduce((sum, task) => sum + task.commentCount, 0),
  },
  actions: {
    async fetchTasks() {
      if (this.loading) return
      this.loading = true
      this.error = ''
      try {
        this.tasks = await taskApi.list()
      } catch (error) {
        this.error = error instanceof Error ? error.message : 'API 连接失败'
      } finally {
        this.loading = false
      }
    },
  },
})
