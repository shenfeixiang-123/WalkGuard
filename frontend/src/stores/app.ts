// UI preferences that work even before sign-in: theme (day/night/auto) and language.
// "Auto" follows sunrise and sunset at the user's home (Birmingham before sign-in).
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { applyLocale, currentLocale, type Locale } from '@/i18n'
import { isDarkNow, nextSunChange, sunTimes } from '@/utils/sun'

export type Theme = 'dark' | 'light'
export type ThemeMode = Theme | 'auto'
const THEME_KEY = 'walkguard.theme'
const BIRMINGHAM = { lat: 52.4508, lng: -1.9305 }

function savedMode(): ThemeMode {
  try {
    const t = localStorage.getItem(THEME_KEY)
    if (t === 'dark' || t === 'light' || t === 'auto') return t
  } catch {
    /* ignore */
  }
  return 'dark' // night-time app: dark by default
}

export const useAppStore = defineStore('app', () => {
  const mode = ref<ThemeMode>(savedMode())
  const theme = ref<Theme>('dark') // what is actually painted
  const locale = ref<Locale>(currentLocale())
  const place = ref(BIRMINGHAM)
  const auto = computed(() => mode.value === 'auto')
  let timer: ReturnType<typeof setTimeout> | undefined

  function paintTheme() {
    document.documentElement.dataset.theme = theme.value
    const meta = document.querySelector('meta[name="theme-color"]')
    meta?.setAttribute('content', theme.value === 'dark' ? '#13163A' : '#FFF8F0')
  }

  /** In auto mode: paint day or night for right now, and wake up at the next sunrise / sunset. */
  function follow() {
    clearTimeout(timer)
    if (mode.value !== 'auto') return
    theme.value = isDarkNow(place.value.lat, place.value.lng) ? 'dark' : 'light'
    paintTheme()
    const next = nextSunChange(place.value.lat, place.value.lng)
    // Re-check at the change (and at least every 30 min, in case the laptop slept).
    const wait = next ? Math.min(next.getTime() - Date.now() + 1000, 30 * 60_000) : 30 * 60_000
    timer = setTimeout(follow, Math.max(wait, 1000))
  }

  function setMode(next: ThemeMode) {
    mode.value = next
    try {
      localStorage.setItem(THEME_KEY, next)
    } catch {
      /* ignore */
    }
    if (next === 'auto') follow()
    else {
      clearTimeout(timer)
      theme.value = next
      paintTheme()
    }
  }

  /** Picking day or night by hand turns auto off. */
  function setTheme(next: Theme) {
    setMode(next)
  }

  /** Where "auto" looks up sunrise / sunset (the user's home once known). */
  function setSunPlace(lat: number | null | undefined, lng: number | null | undefined) {
    place.value = lat != null && lng != null ? { lat, lng } : BIRMINGHAM
    if (mode.value === 'auto') follow()
  }

  /** Today's sunrise and sunset at that place, for the settings hint. */
  const todaySun = computed(() => sunTimes(new Date(), place.value.lat, place.value.lng))

  function setLocale(next: Locale) {
    locale.value = next
    applyLocale(next)
  }

  if (mode.value === 'auto') follow()
  else {
    theme.value = mode.value
    paintTheme()
  }
  applyLocale(locale.value)

  // Coming back to the tab after a while (laptop asleep): catch up straight away.
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible' && mode.value === 'auto') follow()
  })

  return { theme, mode, auto, locale, todaySun, setTheme, setMode, setSunPlace, setLocale }
})
