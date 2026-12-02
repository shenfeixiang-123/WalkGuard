import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { trackPageTransitions } from './transition'
import { useSessionStore } from '@/stores/session'

declare module 'vue-router' {
  interface RouteMeta {
    public?: boolean
    tab?: 'home' | 'routes' | 'buddy' | 'profile'
    titleKey?: string
    phase?: number
  }
}

const routes: RouteRecordRaw[] = [
  { path: '/', redirect: '/home' },
  { path: '/welcome', component: () => import('@/pages/WelcomePage.vue'), meta: { public: true } },
  { path: '/register', component: () => import('@/pages/RegisterPage.vue'), meta: { public: true } },
  { path: '/home', component: () => import('@/pages/HomePage.vue'), meta: { tab: 'home' } },
  { path: '/profile', component: () => import('@/pages/ProfilePage.vue'), meta: { tab: 'profile' } },
  { path: '/profile/edit', component: () => import('@/pages/ProfileEditPage.vue') },
  { path: '/sharing', component: () => import('@/pages/SharingPage.vue') },
  { path: '/trips', component: () => import('@/pages/TripsPage.vue') },

  { path: '/route', component: () => import('@/pages/RoutePage.vue'), meta: { tab: 'routes' } },
  { path: '/trip', component: () => import('@/pages/TripPage.vue') },
  { path: '/sos', component: () => import('@/pages/SosPage.vue') },
  { path: '/fake-call', component: () => import('@/pages/FakeCallPage.vue') },
  { path: '/buddy', component: () => import('@/pages/BuddyPage.vue'), meta: { tab: 'buddy' } },
  { path: '/buddy/match/:id(\\d+)', component: () => import('@/pages/MatchPage.vue'), meta: { tab: 'buddy' } },
  { path: '/watch/:userId(\\d+)', component: () => import('@/pages/WatchPage.vue') },

  { path: '/:pathMatch(.*)*', redirect: '/home' },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior: () => ({ top: 0 }),
})

router.beforeEach(async (to) => {
  const session = useSessionStore()
  if (!session.ready) await session.restore()
  if (!to.meta.public && !session.user) {
    return to.fullPath === '/home' || to.fullPath === '/' ? '/welcome' : { path: '/welcome', query: { next: to.fullPath } }
  }
  if (to.meta.public && session.user) return '/home'
  return true
})

trackPageTransitions(router)

export default router
