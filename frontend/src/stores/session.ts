// Signed-in user + their preferences. Theme/language follow the account after sign-in.
import { defineStore } from 'pinia'
import { ref } from 'vue'
import { api, type AuthResult, type Preferences, type User } from '@/api'
import { ApiError, getToken, setToken } from '@/api/client'
import { useAppStore } from './app'
import { useRoutePlannerStore } from './routePlanner'
import { useTripStore } from './trip'

export const useSessionStore = defineStore('session', () => {
  const user = ref<User | null>(null)
  const prefs = ref<Preferences | null>(null)
  const ready = ref(false)

  function applyAccountLook(p: Preferences) {
    const app = useAppStore()
    app.setMode(p.auto_theme ? 'auto' : p.theme)
    app.setLocale(p.language)
  }

  async function restore() {
    if (getToken()) {
      try {
        const [me, p] = await Promise.all([api.me(), api.preferences()])
        user.value = me
        prefs.value = p
        applyAccountLook(p)
      } catch (err) {
        if (err instanceof ApiError && err.status === 401) setToken(null)
        user.value = null
      }
    }
    ready.value = true
  }

  function signedIn(res: AuthResult) {
    setToken(res.token)
    user.value = res.user
    prefs.value = res.preferences
    applyAccountLook(res.preferences)
  }

  async function login(email: string, password: string) {
    signedIn(await api.login(email, password))
  }

  async function register(name: string, email: string, password: string) {
    const res = await api.register(name, email, password)
    setToken(res.token)
    // Keep the language and theme the visitor already picked before signing up.
    const app = useAppStore()
    try {
      res.preferences = await api.updatePreferences({ language: app.locale, theme: app.theme, auto_theme: app.auto })
    } catch {
      /* keep server defaults */
    }
    signedIn(res)
  }

  async function logout() {
    try {
      await api.logout()
    } catch {
      /* server may be down; sign out locally anyway */
    }
    setToken(null)
    user.value = null
    prefs.value = null
    useTripStore().clear()
    useRoutePlannerStore().reset()
  }

  function setUser(next: User) {
    user.value = next
  }

  async function updatePrefs(changes: Partial<Omit<Preferences, 'user_id'>>) {
    if (!user.value) return
    prefs.value = await api.updatePreferences(changes)
  }

  return { user, prefs, ready, restore, login, register, logout, updatePrefs, setUser }
})
