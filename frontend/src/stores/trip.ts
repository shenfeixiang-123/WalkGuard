// Is Companion Mode on right now? Drives the floating SOS button across pages.
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { api, type TripDetail } from '@/api'

export const useTripStore = defineStore('trip', () => {
  const active = ref<TripDetail | null>(null)
  /** Demo "phone died / no signal": stop all heartbeats and location uploads until restored. */
  const offline = ref(false)
  let lastFetch = 0

  const companionOn = computed(() => active.value?.status === 'active')

  /** Re-check the server, at most every few seconds unless forced. */
  async function refresh(force = false) {
    if (!force && Date.now() - lastFetch < 4000) return
    lastFetch = Date.now()
    try {
      active.value = await api.activeTrip()
    } catch {
      /* signed out or offline: keep the last state */
    }
  }

  function set(trip: TripDetail | null) {
    active.value = trip && trip.status === 'active' ? trip : null
    lastFetch = Date.now()
  }

  function clear() {
    active.value = null
    offline.value = false
    lastFetch = 0
  }

  return { active, offline, companionOn, refresh, set, clear }
})
