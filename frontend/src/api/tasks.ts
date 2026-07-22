import { apiClient } from './client'
import type { AnalysisResult, CommentItem, PaginatedResult, TaskDetail, TaskSummary } from '@/types'

const fetchAllPages = async <T>(path: string, params?: Record<string, string | number>): Promise<T[]> => {
  const pageSize = 100
  const first = await apiClient.get<PaginatedResult<T>>(path, { params: { ...params, page: 1, pageSize } })
  const items = [...first.data.items]
  const pageCount = Math.ceil(first.data.total / pageSize)
  for (let page = 2; page <= pageCount; page += 1) {
    const response = await apiClient.get<PaginatedResult<T>>(path, { params: { ...params, page, pageSize } })
    items.push(...response.data.items)
  }
  return items
}

export const taskApi = {
  async list(): Promise<TaskSummary[]> {
    return fetchAllPages<TaskSummary>('/tasks')
  },
  async detail(id: string): Promise<TaskDetail> {
    const { data } = await apiClient.get<TaskDetail>(`/tasks/${id}`)
    return data
  },
  async analysis(id: string): Promise<AnalysisResult> {
    const { data } = await apiClient.get<AnalysisResult>(`/tasks/${id}/analysis`)
    return data
  },
  async comments(id: string, params?: Record<string, string | number>): Promise<CommentItem[]> {
    return fetchAllPages<CommentItem>(`/tasks/${id}/comments`, params)
  },
  async createScrape(payload: { noteUrl: string; maxComments: number }): Promise<TaskSummary> {
    const { data } = await apiClient.post<TaskSummary>('/tasks/scrape', payload)
    return data
  },
  async importCsv(file: File): Promise<TaskSummary> {
    const body = new FormData()
    body.append('file', file)
    const { data } = await apiClient.post<TaskSummary>('/tasks/import', body)
    return data
  },
  retry: (id: string) => apiClient.post<TaskSummary>(`/tasks/${id}/retry`),
  regenerateReport: (id: string) => apiClient.post<TaskSummary>(`/tasks/${id}/report`),
  async browserStatus(): Promise<{ available: boolean; browser: string | null; browserPath: string | null; message: string }> {
    const { data } = await apiClient.get('/browser/status')
    return data
  },
  exportCsvUrl: (id: string) => `${apiClient.defaults.baseURL}/tasks/${id}/export.csv`,
  reportUrl: (id: string) => `${apiClient.defaults.baseURL}/tasks/${id}/report.pdf`,
}
