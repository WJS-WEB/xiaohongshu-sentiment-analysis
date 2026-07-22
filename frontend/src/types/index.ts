export type TaskStatus = 'pending' | 'waiting_login' | 'scraping' | 'analyzing' | 'reporting' | 'completed' | 'failed' | 'cancelled'

export interface TaskSummary {
  id: string
  sourceType: 'scrape' | 'csv_import'
  sourceName: string
  status: TaskStatus
  progress: number
  commentCount: number
  errorMessage: string | null
  createdAt: string
  updatedAt: string
}

export interface CommentItem {
  id: number
  username: string
  content: string
  publishedAtText: string
  likeCount: number
  sentiment: 'positive' | 'negative' | 'neutral'
}

export interface AnalysisResult {
  statistics: {
    commentCount: number
    userCount: number
    totalLikes: number
    averageLikes: number
    maxLikes: number
    averageCommentLength: number
    maxCommentLength: number
    minCommentLength: number
  }
  sentiment: {
    positiveCount: number
    negativeCount: number
    neutralCount: number
    positiveRatio: number
    negativeRatio: number
    neutralRatio: number
  }
  keywords: Array<{ word: string; weight: number }>
  hotComments: CommentItem[]
  activeUsers: Array<{ username: string; commentCount: number }>
  timeDistribution: Record<string, number>
}

export interface TaskEvent {
  stage: string
  message: string
  progress: number
  createdAt: string
}

export interface TaskDetail extends TaskSummary {
  sourceUrl?: string
  requestedCommentCount?: number
  events?: TaskEvent[]
}

export interface PaginatedResult<T> {
  items: T[]
  page: number
  pageSize: number
  total: number
}
