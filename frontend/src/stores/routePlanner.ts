// Keeps the Route page's work while you visit other pages: the chosen start / destination,
// the planned routes, the crime grid and the street-lighting results. Routes are only planned
// again when the start or destination changes (or after signing in as someone else).
import { defineStore } from 'pinia'
import { ref } from 'vue'
import type { CrimeGrid, Place, RouteInsights, RoutePlan } from '@/api'

export const useRoutePlannerStore = defineStore('routePlanner', () => {
  const userId = ref<number | null>(null)
  const origin = ref<Place | null>(null)
  const originIsDemo = ref(false)
  const dest = ref<Place | null>(null)
  const plan = ref<RoutePlan | null>(null)
  const selectedId = ref<string | null>(null)
  const crime = ref<CrimeGrid | null>(null)
  const insights = ref<RouteInsights | null>(null)
  const showCrime = ref(true)
  const showLight = ref(true)

  /** True when there is a plan to show for this user (so the page can skip locating and planning). */
  function hasPlanFor(id: number | undefined) {
    return !!id && userId.value === id && !!plan.value && !!origin.value && !!dest.value
  }

  function reset(id: number | null = null) {
    userId.value = id
    origin.value = dest.value = null
    originIsDemo.value = false
    plan.value = crime.value = insights.value = null
    selectedId.value = null
  }

  return { userId, origin, originIsDemo, dest, plan, selectedId, crime, insights, showCrime, showLight, hasPlanFor, reset }
})
