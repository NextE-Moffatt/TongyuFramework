import { createRouter, createWebHashHistory } from 'vue-router'

// Hash 路由便于嵌入 WebView，静态部署也无需额外配置路径回退。
const router = createRouter({
  history: createWebHashHistory(import.meta.env.BASE_URL),
  routes: [
    { path: '/', redirect: '/chat' },
    {
      path: '/chat',
      name: 'chat',
      component: () => import('../views/chat.vue'),
      meta: { title: '任务' },
    },
    {
      path: '/scheduled',
      name: 'scheduled',
      component: () => import('../views/placeholder.vue'),
      meta: { title: '定时任务', icon: 'clock-o' },
    },
    {
      path: '/discover',
      name: 'discover',
      component: () => import('../views/discover.vue'),
      meta: { title: '发现' },
    },
    {
      path: '/experts',
      name: 'experts',
      component: () => import('../views/experts.vue'),
      meta: { title: '专家', hideTabbar: true },
    },
    {
      path: '/profile',
      name: 'profile',
      component: () => import('../views/profile.vue'),
      meta: { title: '我的', icon: 'user-o' },
    },
    { path: '/:pathMatch(.*)*', redirect: '/chat' },
  ],
})

export default router
