<script setup lang="ts">
// Figma 21 / 22 · What a trusted contact sees: normal (read-only trip) or alert.
// Alert actions in priority order: Call {name} → Call 999 → I'm on my way.
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import { AlertTriangle, BatteryLow, Clock, Footprints, MessageSquare, Phone, ShieldCheck } from 'lucide-vue-next'
import { api, type WatchView } from '@/api'
import SpotArt from '@/components/art/SpotArt.vue'
import ListRow from '@/components/ListRow.vue'
import MapView from '@/components/MapView.vue'
import PageHeader from '@/components/PageHeader.vue'
import SwButton from '@/components/SwButton.vue'
import SwCard from '@/components/SwCard.vue'
import SwChip from '@/components/SwChip.vue'
import UserAvatar from '@/components/UserAvatar.vue'
import { useFormat } from '@/composables/format'
import { usePolling } from '@/composables/polling'
import { useAppStore } from '@/stores/app'
import { useSessionStore } from '@/stores/session'
import type { LatLng } from '@/utils/geo'

const route = useRoute()
const fmt = useFormat()
const session = useSessionStore()
const app = useAppStore()

const view = ref<WatchView | null>(null)
const missing = ref(false)
const busy = ref(false)

const personId = computed(() => Number(route.params.userId))
const name = computed(() => (view.value?.person.name ?? '').split(' ')[0])

usePolling(async () => {
  try {
    view.value = await api.watch(personId.value)
  } catch {
    missing.value = true
  }
}, 5000)

const trip = computed(() => view.value?.trip ?? null)
const alert = computed(() => view.value?.alert ?? null)
const lastLoc = computed<LatLng | null>(() => {
  const loc = trip.value?.last_location
  if (loc) return [loc.lat, loc.lng]
  return alert.value?.lat != null && alert.value.lng != null ? [alert.value.lat, alert.value.lng] : null
})
const updatedAt = computed(() => trip.value?.last_location?.recorded_at ?? alert.value?.created_at ?? null)
const updatedText = computed(() => {
  const n = fmt.minutesAgo(updatedAt.value)
  return n < 1 ? 'watch.updatedNow' : 'watch.updated'
})
// Planned route (green, red during an alert) with the path actually walked so far (blue) on top.
const routes = computed(() => {
  const t = trip.value
  if (!t) return []
  const planned = t.points?.length ? [{ id: `plan${t.id}`, points: t.points, active: true, color: alert.value ? (app.theme === 'dark' ? '#FF7466' : '#D63C2E') : undefined }] : []
  const walked = (t.trail?.length ?? 0) >= 2 ? [{ id: `walk${t.id}`, points: t.trail!, top: true }] : []
  return [...planned, ...walked]
})
const origin = computed<LatLng | null>(() =>
  trip.value?.origin_lat != null && trip.value?.origin_lng != null ? [trip.value.origin_lat, trip.value.origin_lng] : null,
)
const dest = computed<LatLng | null>(() =>
  trip.value?.dest_lat != null && trip.value?.dest_lng != null ? [trip.value.dest_lat, trip.value.dest_lng] : null,
)
const iAmOnMyWay = computed(() => !!alert.value?.responses.some((r) => r.viewer_id === session.user?.id && r.action === 'on_my_way'))
const others = computed(() => (alert.value?.responses ?? []).filter((r) => r.viewer_id !== session.user?.id))
const phone = computed(() => view.value?.person.phone ?? null)

async function respond(action: 'on_my_way' | 'called') {
  if (!alert.value) return
  busy.value = true
  try {
    const updated = await api.respondAlert(alert.value.id, action)
    if (view.value) view.value.alert = updated
  } finally {
    busy.value = false
  }
}

function callPerson() {
  if (alert.value) respond('called')
  if (phone.value) window.location.href = `tel:${phone.value.replace(/\s+/g, '')}`
}
</script>

<template>
  <main class="page watch-page">
    <PageHeader :title="view ? $t('watch.title', { name }) : '…'" back="/sharing?tab=others">
      <SwChip v-if="view?.state === 'sharing'" tone="success" :icon="ShieldCheck">{{ $t('watch.sharing') }}</SwChip>
    </PageHeader>

    <SwCard v-if="missing && !view" class="empty">
      <SpotArt kind="pin" :size="72" />
      <p class="text-muted">{{ $t('sharing.noOne') }}</p>
    </SwCard>

    <template v-if="view">
      <!-- Alert state -->
      <SwCard v-if="alert" tone="danger" class="alert">
        <div class="row alert__head">
          <SpotArt kind="alert" :size="56" />
          <div class="stack">
            <strong class="title-md">
              {{ alert.kind === 'sos' ? $t('watch.alertSos', { name }) : alert.kind === 'lost_contact' ? $t('lost.watchTitle', { name }) : $t('watch.alertNoResponse', { name }) }}
            </strong>
            <span class="text-sm text-muted">{{ fmt.time(alert.created_at) }}</span>
            <span v-if="alert.kind === 'lost_contact'" class="text-sm">
              {{ $t('lost.watchSub', { time: fmt.time(alert.last_seen_at ?? alert.created_at) }) }}
              <template v-if="alert.battery_level != null"> {{ $t('lost.lastBattery', { n: Math.round(alert.battery_level * 100) }) }}</template>
            </span>
          </div>
        </div>
      </SwCard>

      <!-- Map -->
      <SwCard v-if="lastLoc || trip" flush>
        <MapView :routes="routes" :origin="origin" :dest="dest" :me="lastLoc" height="240px" :label="$t('watch.lastSeen')" />
        <div v-if="trip" class="legend" aria-hidden="true">
          <span><i class="legend__line" :style="{ background: alert ? 'var(--danger)' : 'var(--primary)' }" />{{ $t('watch.plannedRoute') }}</span>
          <span><i class="legend__line" style="background: var(--success)" />{{ $t('watch.walkedSoFar') }}</span>
        </div>
      </SwCard>

      <SwCard v-if="lastLoc">
        <ListRow :icon="Clock" :tone="alert ? 'danger' : 'muted'" :title="alert ? $t('watch.lastSeen') : $t(updatedText, { n: fmt.minutesAgo(updatedAt) })"
                 :subtitle="alert ? $t(updatedText, { n: fmt.minutesAgo(updatedAt) }) : trip?.dest_label">
          <template #right>
            <span v-if="trip && !alert" class="eta">{{ $t('watch.eta', { time: fmt.time(trip.eta) }) }}</span>
          </template>
        </ListRow>
        <div v-if="trip && !alert" class="bar" aria-hidden="true">
          <span class="bar__fill" :style="{ width: `${(trip.progress?.fraction ?? 0) * 100}%` }" />
        </div>
      </SwCard>

      <SwCard v-if="!alert && trip?.battery_low_at" tone="warn">
        <p class="row warn"><BatteryLow :size="18" aria-hidden="true" />{{ $t('battery.watch', { name, n: Math.round((trip.battery_level ?? 0) * 100) }) }}</p>
      </SwCard>

      <SwCard v-if="view.check && !alert" tone="warn">
        <p class="row warn"><AlertTriangle :size="18" aria-hidden="true" />{{ $t('watch.checkPending', { name }) }}</p>
      </SwCard>

      <!-- Actions -->
      <div v-if="alert" class="stack actions">
        <SwButton variant="danger" :icon="Phone" :disabled="!phone" @click="callPerson">{{ $t('watch.call', { name }) }}</SwButton>
        <p v-if="!phone" class="text-xs text-muted center">{{ $t('watch.noPhone', { name }) }}</p>
        <a href="tel:999" class="link-btn">
          <SwButton variant="danger-outline" :icon="Phone">{{ $t('watch.call999') }}</SwButton>
        </a>
        <SwButton v-if="!iAmOnMyWay" variant="secondary" :icon="Footprints" :loading="busy" @click="respond('on_my_way')">
          {{ $t('watch.onMyWay') }}
        </SwButton>
        <SwCard v-else tone="success">
          <p class="row ok"><Footprints :size="18" aria-hidden="true" />{{ $t('watch.youreOnWay', { name }) }}</p>
        </SwCard>
        <template v-if="others.length">
          <p class="section-label">{{ $t('watch.othersResponded') }}</p>
          <SwCard>
            <ListRow
              v-for="r in others"
              :key="`${r.viewer_id}${r.action}`"
              :title="r.action === 'on_my_way' ? $t('alert.onTheirWay', { name: r.name }) : $t('alert.called', { name: r.name })"
              :subtitle="fmt.time(r.created_at)"
            >
              <template #lead><UserAvatar :initial="r.initial" :color="r.avatar_color" :avatar="r.avatar" :size="32" /></template>
            </ListRow>
          </SwCard>
        </template>
      </div>

      <div v-else-if="trip" class="grid-2 actions">
        <a :href="phone ? `tel:${phone.replace(/\s+/g, '')}` : undefined" class="link-btn">
          <SwButton variant="secondary" :icon="Phone" :disabled="!phone">{{ $t('watch.call', { name }) }}</SwButton>
        </a>
        <a :href="phone ? `sms:${phone.replace(/\s+/g, '')}` : undefined" class="link-btn">
          <SwButton variant="secondary" :icon="MessageSquare" :disabled="!phone">{{ $t('watch.message') }}</SwButton>
        </a>
      </div>

      <SwCard v-if="view.state === 'idle'" class="idle">
        <UserAvatar :initial="view.person.initial" :color="view.person.avatar_color" :avatar="view.person.avatar" :size="56" dim />
        <p class="text-muted center">{{ $t('watch.idle', { name }) }}</p>
      </SwCard>

      <p v-if="trip && !alert" class="text-xs text-faint center">{{ $t('watch.readOnly', { name }) }}</p>
    </template>
  </main>
</template>

<style scoped>
.empty { align-items: center; text-align: center; padding: 24px; }
.alert__head { gap: 12px; align-items: center; }
.alert__head .stack { gap: 2px; }
.eta { font-weight: 700; font-size: 15px; white-space: nowrap; }
.bar { height: 8px; border-radius: 4px; background: var(--surface-2); overflow: hidden; }
.bar__fill { display: block; height: 100%; border-radius: 4px; background: var(--success-text); transition: width 0.6s ease; }
.warn { gap: 10px; color: var(--warn-text); font-weight: 600; }
.ok { gap: 10px; color: var(--success-text); font-weight: 600; }
.actions { gap: 10px; }
.grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
.link-btn { display: block; }
.idle { align-items: center; padding: 28px 20px; }
.legend { display: flex; gap: 16px; padding: 10px 16px 12px; font-size: 12px; color: var(--text-muted); }
.legend span { display: inline-flex; align-items: center; gap: 6px; }
.legend__line { display: inline-block; width: 18px; height: 4px; border-radius: 2px; }
</style>
