import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '../stores/auth'
import { useCryptoStore } from '../stores/crypto'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', name: 'login', component: () => import('../views/LoginView.vue') },
    { path: '/register', name: 'register', component: () => import('../views/RegisterView.vue') },
    { path: '/setup', name: 'setup', component: () => import('../views/SetupView.vue') },
    {
      path: '/',
      component: () => import('../components/AppLayout.vue'),
      meta: { requiresAuth: true },
      children: [
        { path: '', name: 'dashboard', component: () => import('../views/DashboardView.vue') },
        { path: 'rooms', name: 'rooms', component: () => import('../views/RoomsView.vue') },
        { path: 'rooms/:id', name: 'chat', component: () => import('../views/ChatView.vue') },
        { path: 'rooms/:id/settings', name: 'room-settings', component: () => import('../views/RoomSettingsView.vue') },
        { path: 'library/characters', name: 'characters', component: () => import('../views/CharactersView.vue') },
        { path: 'library/worldbooks', name: 'worldbooks', component: () => import('../views/WorldBooksView.vue') },
        { path: 'providers', name: 'providers', component: () => import('../views/ProvidersView.vue') },
        { path: 'settings/account', name: 'account', component: () => import('../views/AccountView.vue') },
        { path: 'admin/invites', name: 'admin-invites', component: () => import('../views/AdminInvitesView.vue'), meta: { requiresAdmin: true } },
        { path: 'admin/users', name: 'admin-users', component: () => import('../views/AdminUsersView.vue'), meta: { requiresAdmin: true } },
      ],
    },
  ],
})

router.beforeEach(async (to) => {
  const auth = useAuthStore()
  if (to.meta.requiresAuth) {
    if (!auth.token) {
      return { name: 'login' }
    }
    // Check crypto key integrity — kick to login if missing
    const derivedKey = sessionStorage.getItem('derived_key')
    const encryptedBlob = localStorage.getItem('encrypted_blob')
    if (!derivedKey || !encryptedBlob) {
      auth.logout()
      return { name: 'login' }
    }
    const crypto = useCryptoStore()
    if (!crypto.derivedKey) {
      const restored = await crypto.tryRestore()
      if (restored === null) {
        auth.logout()
        return { name: 'login' }
      }
    }
    // Admin route guard
    if (to.meta.requiresAdmin && !auth.isAdmin) {
      return { name: 'dashboard' }
    }
  }
})

export default router
