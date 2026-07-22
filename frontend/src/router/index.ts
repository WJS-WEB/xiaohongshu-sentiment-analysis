import { createRouter, createWebHistory } from 'vue-router'
import DashboardPage from '@/pages/DashboardPage.vue'
import TasksPage from '@/pages/TasksPage.vue'
import TaskDetailPage from '@/pages/TaskDetailPage.vue'
import AnalysisPage from '@/pages/AnalysisPage.vue'
import CommentsPage from '@/pages/CommentsPage.vue'
import ReportsPage from '@/pages/ReportsPage.vue'

const routes = [
  {
    path: '/',
    name: 'dashboard',
    component: DashboardPage,
  },
  {
    path: '/tasks',
    name: 'tasks',
    component: TasksPage,
  },
  {
    path: '/tasks/:id',
    name: 'task-detail',
    component: TaskDetailPage,
  },
  {
    path: '/tasks/:id/analysis',
    name: 'analysis',
    component: AnalysisPage,
  },
  {
    path: '/tasks/:id/comments',
    name: 'comments',
    component: CommentsPage,
  },
  {
    path: '/reports',
    name: 'reports',
    component: ReportsPage,
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

export default router
