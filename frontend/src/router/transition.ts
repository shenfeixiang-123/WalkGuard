import { ref } from 'vue'
import type { RouteLocationNormalized, Router } from 'vue-router'

/**
 * Which page transition to play:
 *  - 'tab'     switching between the bottom tabs → quick cross-fade
 *  - 'forward' opening a page → it slides in from the right over the current one
 *  - 'back'    going back (back button, browser back, swipe) → the page slides away to the right
 */
export type PageTransition = 'tab' | 'forward' | 'back'
export const pageTransition = ref<PageTransition>('forward')

const position = () => (window.history.state as { position?: number } | null)?.position ?? 0

function topLevelTab(r: RouteLocationNormalized) {
  return r.meta.tab && r.matched.length && !r.params.id ? (r.meta.tab as string) : null
}

export function trackPageTransitions(router: Router) {
  let last = position()
  router.afterEach((to, from, failure) => {
    if (failure) return
    const now = position() // vue-router numbers history entries: going back lowers it
    const toTab = topLevelTab(to)
    const fromTab = topLevelTab(from)
    if ((toTab && fromTab && toTab !== fromTab) || (!from.matched.length) || (to.meta.public !== from.meta.public)) {
      pageTransition.value = 'tab' // tabs, first load, signing in / out
    } else {
      pageTransition.value = now < last ? 'back' : 'forward'
    }
    last = now
  })
}
