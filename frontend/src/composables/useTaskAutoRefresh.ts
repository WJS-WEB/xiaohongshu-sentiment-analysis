import { computed, onBeforeUnmount, onMounted, watch } from 'vue'
import { useTaskStore } from '@/stores/tasks'

const ACTIVE_STATUSES = new Set(['pending', 'waiting_login', 'scraping', 'analyzing', 'reporting'])

export function useTaskAutoRefresh(interval = 3000) {
  const store = useTaskStore()
  const hasActiveTasks = computed(() => store.tasks.some((task) => ACTIVE_STATUSES.has(task.status)))
  let timer: number | undefined
  let disposed = false

  const clearTimer = () => {
    if (timer !== undefined) window.clearTimeout(timer)
    timer = undefined
  }

  const schedule = (delay = interval) => {
    clearTimer()
    if (!disposed && hasActiveTasks.value && document.visibilityState === 'visible') {
      timer = window.setTimeout(refresh, delay)
    }
  }

  const refresh = async () => {
    clearTimer()
    if (disposed || document.visibilityState !== 'visible') return
    await store.fetchTasks()
    schedule()
  }

  const handleVisibilityChange = () => {
    if (document.visibilityState === 'visible') refresh()
    else clearTimer()
  }

  const stopWatch = watch(hasActiveTasks, (active) => {
    if (active) schedule(0)
    else clearTimer()
  })

  onMounted(async () => {
    disposed = false
    document.addEventListener('visibilitychange', handleVisibilityChange)
    await refresh()
  })

  onBeforeUnmount(() => {
    disposed = true
    clearTimer()
    stopWatch()
    document.removeEventListener('visibilitychange', handleVisibilityChange)
  })

  return { refresh, hasActiveTasks }
}
