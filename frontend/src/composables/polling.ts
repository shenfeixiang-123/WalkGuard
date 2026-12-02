import { onBeforeUnmount, onMounted, ref } from 'vue'

/** Run `fn` now and every `ms` while the component is mounted (skips while a call is in flight). */
export function usePolling(fn: () => Promise<unknown>, ms: number) {
  let timer: ReturnType<typeof setInterval> | undefined
  let busy = false
  const tick = async () => {
    if (busy) return
    busy = true
    try {
      await fn()
    } catch {
      /* next tick retries */
    } finally {
      busy = false
    }
  }
  onMounted(() => {
    tick()
    timer = setInterval(tick, ms)
  })
  onBeforeUnmount(() => clearInterval(timer))
  return { refresh: tick }
}

/** Seconds left until an ISO deadline, updated every second. */
export function useSecondsLeft(deadline: () => string | null | undefined) {
  const left = ref(0)
  const update = () => {
    const d = deadline()
    left.value = d ? Math.max(0, Math.ceil((new Date(d).getTime() - Date.now()) / 1000)) : 0
  }
  let timer: ReturnType<typeof setInterval> | undefined
  onMounted(() => {
    update()
    timer = setInterval(update, 500)
  })
  onBeforeUnmount(() => clearInterval(timer))
  return left
}
