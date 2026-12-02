// Battery level for Companion Mode: sent with heartbeats so friends can be told before the phone dies.
// navigator.getBattery() exists in Chrome / Edge (desktop and Android) but not in Safari or Firefox;
// there we simply don't know, and lost-contact detection (no heartbeat) still covers a dead phone.
import { computed, ref } from 'vue'

interface BatteryLike extends EventTarget {
  level: number
  charging: boolean
}

const level = ref<number | null>(null)
const charging = ref<boolean | null>(null)
const supported = ref(false)
const simulated = ref<number | null>(null) // demo button "low battery"
let started = false

async function start() {
  started = true
  const nav = navigator as Navigator & { getBattery?: () => Promise<BatteryLike> }
  if (!nav.getBattery) return
  try {
    const battery = await nav.getBattery()
    supported.value = true
    const update = () => {
      level.value = battery.level
      charging.value = battery.charging
    }
    update()
    battery.addEventListener('levelchange', update)
    battery.addEventListener('chargingchange', update)
  } catch {
    /* blocked by the browser: treat as unknown */
  }
}

export const LOW_BATTERY = 0.15
export const POWER_SAVE_BELOW = 0.2

export function useBattery() {
  if (!started) void start()
  const effectiveLevel = computed(() => simulated.value ?? level.value)
  const effectiveCharging = computed(() => (simulated.value != null ? false : charging.value))
  return {
    level: effectiveLevel,
    charging: effectiveCharging,
    supported: computed(() => supported.value || simulated.value != null),
    simulated: computed(() => simulated.value != null),
    /** Battery saving: upload location less often when the phone is low and not charging. */
    powerSave: computed(() => effectiveLevel.value != null && effectiveLevel.value <= POWER_SAVE_BELOW && !effectiveCharging.value),
    simulateLow: (value = 0.12) => (simulated.value = value),
    clearSimulation: () => (simulated.value = null),
    /** What to send to the server: nulls when the browser can't tell. */
    payload: () => ({ battery_level: effectiveLevel.value, battery_charging: effectiveCharging.value }),
  }
}
