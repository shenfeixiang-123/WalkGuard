<script setup lang="ts">
import { computed, onBeforeUnmount, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import AppToast from '@/components/AppToast.vue'
import IncomingAlertBanner from '@/components/IncomingAlertBanner.vue'
import SosFab from '@/components/SosFab.vue'
import TabBar from '@/components/TabBar.vue'
import { useAppStore } from '@/stores/app'
import { useSessionStore } from '@/stores/session'
import { useTripStore } from '@/stores/trip'
import { useToastStore } from '@/stores/toast'
import { api } from '@/api'
import { useBattery } from '@/composables/battery'
import { pageTransition } from '@/router/transition'

const app = useAppStore() // paints theme + language on start
const route = useRoute()
const session = useSessionStore()
// "Auto" appearance follows sunrise / sunset at the user's home.
watch(() => [session.user?.home_lat, session.user?.home_lng], ([lat, lng]) => app.setSunPlace(lat, lng), { immediate: true })
const trip = useTripStore()
const showTabs = computed(() => Boolean(route.meta.tab))

// The floating SOS button only appears while Companion Mode is on:
// on the trip page itself, and on the tab pages so it follows you around.
const showSos = computed(() => trip.companionOn && (showTabs.value || route.path === '/trip'))

watch(
  () => [route.path, session.user?.id],
  () => (session.user ? trip.refresh() : trip.clear()),
  { immediate: true },
)

// Companion Mode heartbeat (any page): lets the server notice a phone that goes quiet,
// and carries the battery level so friends hear about a low battery before it dies.
const { t } = useI18n()
const toast = useToastStore()
const battery = useBattery()
const HEARTBEAT_MS = 15_000
let beat: ReturnType<typeof setInterval> | undefined

async function heartbeat() {
  const id = trip.active?.id
  if (!id || !trip.companionOn || trip.offline) return
  try {
    const res = await api.heartbeat(id, battery.payload())
    if (res.low_battery_notified) toast.show(t('battery.notified', { n: Math.round((battery.level.value ?? 0) * 100) }))
    if (!res.active) trip.refresh(true)
  } catch {
    /* no signal: the server will notice the silence */
  }
}

watch(
  () => [trip.companionOn, trip.active?.id] as const,
  ([on]) => {
    clearInterval(beat)
    beat = undefined
    if (on) {
      heartbeat()
      beat = setInterval(heartbeat, HEARTBEAT_MS)
    }
  },
  { immediate: true },
)
// Low battery (or the demo button): tell the server right away rather than at the next beat.
watch(() => battery.level.value != null && battery.level.value <= 0.15 && !battery.charging.value, (low) => low && heartbeat())
onBeforeUnmount(() => clearInterval(beat))
</script>

<template>
  <div class="device">
    <!-- Sheets and full-screen panels are teleported here so they stay put while the page scrolls. -->
    <div id="overlay-root" />
    <!-- Each page scrolls in its own layer, so the old and new page can overlap while they animate. -->
    <RouterView v-slot="{ Component, route: r }">
      <Transition :name="`page-${pageTransition}`">
        <div :key="r.path" class="scroll view">
          <component :is="Component" />
        </div>
      </Transition>
    </RouterView>
    <SosFab v-if="showSos" :above-tabs="showTabs" />
    <TabBar v-if="showTabs" />
    <IncomingAlertBanner />
    <AppToast />
  </div>
</template>
