import { createRouter, createWebHistory } from 'vue-router'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    { path: '/', name: 'home', component: () => import('../views/HomeView.vue') },
    { path: '/project', name: 'project', component: () => import('../views/ProjectView.vue') },
    { path: '/project/:id', name: 'project-workbench', component: () => import('../views/ProjectWorkbench.vue') },
    { path: '/import', name: 'import', component: () => import('../views/ImportView.vue') },
    { path: '/graph', name: 'graph', component: () => import('../views/GraphPage.vue') },
    { path: '/simulation', name: 'simulation', component: () => import('../views/SimPage.vue') },
    { path: '/report', name: 'report', component: () => import('../views/ReportPage.vue') },
    { path: '/branches', name: 'branches', component: () => import('../views/BranchesView.vue') },
  ],
})

export default router
