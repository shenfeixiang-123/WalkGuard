<script setup lang="ts">
// Figma 04 · Companion Mode — live trip with shared location, ETA and arrival feedback.
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { AlertTriangle, BatteryLow, Car, CheckCircle2, Pause, Phone, Play, ShieldCheck, Signpost, Star, Wifi, WifiOff } from 'lucide-vue-next'
import { api, type CheckTrigger, type FeedbackIssue, type RouteInsights, type TripDetail } from '@/api'
import AlertStatus from '@/components/AlertStatus.vue'
import SafetyCheckSheet from '@/components/SafetyCheckSheet.vue'
import BottomSheet from '@/components/BottomSheet.vue'
import SpotArt from '@/components/art/SpotArt.vue'
import WalkProgress from '@/components/art/WalkProgress.vue'
import ListRow from '@/components/ListRow.vue'
import SafetyPointsList from '@/components/SafetyPointsList.vue'
import MapView from '@/components/MapView.vue'
import PageHeader from '@/components/PageHeader.vue'
import SegmentedControl from '@/components/SegmentedControl.vue'
import SwButton from '@/components/SwButton.vue'
import SwCard from '@/components/SwCard.vue'
import SwChip from '@/components/SwChip.vue'
import { LOW_BATTERY, useBattery } from '@/composables/battery'
import { currentPosition, watchPosition, type Fix } from '@/composables/geolocation'
import { useFormat } from '@/composables/format'
import { usePolling } from '@/composables/polling'
import { useToastStore } from '@/stores/toast'
import { useTripStore } from '@/stores/trip'
import { haversine, pathLength, pointAt, type LatLng } from '@/utils/geo'

type Source = 'gps' | 'simulate'

const { t } = useI18n()
const fmt = useFormat()
const route = useRoute()
const router = useRouter()
const toast = useToastStore()
const tripStore = useTripStore()
const battery = useBattery()

const trip = ref<TripDetail | null>(null)
const loading = ref(true)
const me = ref<LatLng | null>(null)
const viewers = ref<string[]>([])

const source = ref<Source>('simulate')
const speed = ref<'1' | '5' | '20'>('5')
const gpsDenied = ref(false)
const paused = ref(false)
const answering = ref(false)

const arrivedOpen = ref(false)
const rating = ref(0)
const issues = ref<FeedbackIssue[]>([])
const ISSUE_KEYS: FeedbackIssue[] = ['street_light', 'isolated', 'crowded', 'construction', 'felt_unsafe']

const WALK = 1.35 // m/s
let simTimer: ReturnType<typeof setInterval> | undefined
let stopGps: (() => void) | undefined
let walked = 0
let lastSent = 0
let sending = false

const points = computed<LatLng[]>(() => trip.value?.points ?? [])
const tripRoutes = computed(() => [{ id: `trip-${trip.value?.id}`, points: points.value, active: true }])
const total = computed(() => pathLength(points.value))
const dest = computed<LatLng | null>(() =>
  trip.value?.dest_lat != null && trip.value?.dest_lng != null ? [trip.value.dest_lat, trip.value.dest_lng] : null,
)
const remainingM = computed(() => trip.value?.progress.remaining_m ?? trip.value?.distance_m ?? 0)
const remainingText = computed(() => {
  const m = remainingM.value
  const d = m >= 1000 ? t('route.km', { n: (m / 1000).toFixed(1) }) : `${Math.round(m)} m`
  const mins = trip.value?.eta ? Math.max(0, Math.round((new Date(trip.value.eta).getTime() - Date.now()) / 60000)) : 0
  return t('trip.remaining', { d, m: fmt.duration(mins) })
})
const fraction = computed(() => trip.value?.progress.fraction ?? 0)
const offRoute = computed(() => trip.value?.progress.off_route_m ?? 0)
const batteryPct = computed(() => (battery.level.value == null ? null : Math.round(battery.level.value * 100)))
const batteryLow = computed(() => battery.level.value != null && battery.level.value <= LOW_BATTERY && !battery.charging.value)

// Street lighting glow + safety points along this trip's route (loaded once).
const insight = ref<RouteInsights['routes'][string] | null>(null)
let insightRetry: ReturnType<typeof setTimeout> | undefined
async function loadInsight(retry = false) {
  if (points.value.length < 2) return
  try {
    const res = await api.routeInsights([{ id: 'trip', points: points.value }])
    insight.value = res.routes.trip ?? null
    if (!retry && (res.partial || res.source === 'demo')) insightRetry = setTimeout(() => loadInsight(true), 10000)
  } catch {
    insight.value = null
  }
}

const sharingText = computed(() =>
  viewers.value.length ? t('trip.sharingWith', { names: viewers.value.join(', ') }) : t('trip.sharingNobody'),
)

async function send(fix: { lat: number; lng: number; accuracy_m?: number | null; speed_mps?: number | null; demo?: boolean }) {
  if (!trip.value || sending || tripStore.offline) return
  sending = true
  try {
    trip.value = await api.sendLocation(trip.value.id, { ...fix, ...battery.payload() })
    if (trip.value.low_battery_notified) toast.show(t('battery.notified', { n: batteryPct.value ?? 0 }))
    if (remainingM.value <= 30) arrive()
  } catch {
    /* keep walking; the next update will retry */
  } finally {
    sending = false
  }
}

// ---- demo walk: move along the planned route
function startSimulation() {
  stopTracking()
  paused.value = false
  const step = 2 // seconds
  simTimer = setInterval(() => {
    const factor = Number(speed.value)
    walked = Math.min(walked + WALK * factor * step, total.value)
    me.value = pointAt(points.value, walked)
    send({ lat: me.value[0], lng: me.value[1], accuracy_m: 5, speed_mps: WALK * factor, demo: true })
  }, step * 1000)
}

// ---- real GPS
function startGps() {
  stopTracking()
  stopGps = watchPosition(
    (fix: Fix) => {
      me.value = fix.point
      // Battery saving: upload every 20 s instead of every 5 s when the phone is low.
      if (Date.now() - lastSent > (battery.powerSave.value ? 20000 : 5000)) {
        lastSent = Date.now()
        send({ lat: fix.point[0], lng: fix.point[1], accuracy_m: fix.accuracy, speed_mps: fix.speed })
      }
    },
    () => {
      gpsDenied.value = true
      source.value = 'simulate'
    },
  )
}

function stopTracking() {
  clearInterval(simTimer)
  simTimer = undefined
  stopGps?.()
  stopGps = undefined
}

watch(source, (s) => (s === 'gps' ? startGps() : startSimulation()))

// ---- safety checks (phase 3)
// Keep the open check / alert fresh even while nothing is being sent (paused demo, GPS standing still).
usePolling(async () => {
  if (!trip.value || trip.value.status !== 'active' || tripStore.offline) return
  const latest = await api.activeTrip()
  if (latest && latest.id === trip.value.id) {
    trip.value = { ...trip.value, check: latest.check, alert: latest.alert, eta: latest.eta, progress: latest.progress }
  }
}, 4000)

function pauseSimulation() {
  clearInterval(simTimer)
  simTimer = undefined
  paused.value = true
}

async function demoTrigger(trigger: CheckTrigger) {
  if (!trip.value) return
  if (source.value === 'simulate') pauseSimulation()
  trip.value = await api.demoCheck(trip.value.id, trigger)
}

// Demo: "phone died / no signal" — stop sending anything; friends get a lost-contact alert.
async function demoLost() {
  if (!trip.value) return
  if (source.value === 'simulate') pauseSimulation()
  tripStore.offline = true
  trip.value = await api.demoLost(trip.value.id)
}

function reconnect() {
  tripStore.offline = false
  tripStore.refresh(true)
  if (source.value === 'simulate') startSimulation()
  toast.show(t('lost.back'))
}

// Demo: pretend the battery is at 12 % (Chrome reports the real level; Safari can't).
function toggleLowBattery() {
  if (battery.simulated.value) battery.clearSimulation()
  else battery.simulateLow(0.12)
}

async function answer(response: 'ok' | 'changed_transport' | 'help') {
  if (!trip.value?.check) return
  answering.value = true
  try {
    trip.value = await api.answerCheck(trip.value.id, trip.value.check.id, response)
    if (response !== 'help') {
      toast.show(t('check.thanks'))
      if (source.value === 'simulate' && paused.value) startSimulation()
    }
  } finally {
    answering.value = false
  }
}

async function cancelAlert() {
  const alert = trip.value?.alert
  if (!alert || !window.confirm(t('alert.cancelConfirm'))) return
  await api.resolveAlert(alert.id)
  if (trip.value) trip.value = { ...trip.value, alert: null, check: null }
  toast.show(t('alert.cancelled'))
}

async function arrive() {
  if (!trip.value || trip.value.status !== 'active') return
  stopTracking()
  trip.value = await api.endTrip(trip.value.id, 'arrived')
  tripStore.set(null)
  if (dest.value) me.value = dest.value
  arrivedOpen.value = true
}

async function endEarly() {
  if (!trip.value || !window.confirm(t('trip.endConfirm'))) return
  stopTracking()
  await api.endTrip(trip.value.id, 'ended')
  tripStore.set(null)
  router.push('/home')
}

function toggleIssue(key: FeedbackIssue) {
  issues.value = issues.value.includes(key) ? issues.value.filter((k) => k !== key) : [...issues.value, key]
}

async function submitFeedback() {
  if (trip.value && rating.value) {
    await api.tripFeedback(trip.value.id, rating.value, issues.value).catch(() => {})
    toast.show(t('trip.thanks'))
  }
  arrivedOpen.value = false
  router.push('/home')
}

onMounted(async () => {
  try {
    const [active, sharing] = await Promise.all([api.activeTrip(), api.sharingOutgoing().catch(() => null)])
    trip.value = active
    tripStore.set(active)
    viewers.value = sharing?.share_during_companion ? sharing.people.filter((p) => p.can_view_trips).map((p) => p.name) : []
  } finally {
    loading.value = false
  }
  if (!trip.value) return

  loadInsight()
  const last = trip.value.last_location
  me.value = last ? [last.lat, last.lng] : points.value[0]
  walked = (trip.value.progress.fraction ?? 0) * total.value

  // Use real GPS only when the phone is actually near the route; otherwise run the demo walk.
  if (route.query.demo !== '1') {
    const fix = await currentPosition(4000)
    if (fix && haversine(fix.point, me.value ?? points.value[0]) < 400) {
      source.value = 'gps'
      return // the watcher starts GPS tracking
    }
  }
  startSimulation()
})

onBeforeUnmount(() => {
  stopTracking()
  clearTimeout(insightRetry)
})
</script>

<template>
  <main class="page trip-page">
    <PageHeader :title="$t('trip.title')" back="/home">
      <SwChip v-if="trip?.status === 'active'" tone="success" :icon="ShieldCheck">{{ $t('trip.on') }}</SwChip>
    </PageHeader>

    <p v-if="loading" class="text-muted">{{ $t('common.loading') }}</p>

    <SwCard v-else-if="!trip" class="empty">
      <p class="text-muted">{{ $t('trip.noTrip') }}</p>
      <RouterLink to="/route" custom v-slot="{ navigate }">
        <SwButton @click="navigate">{{ $t('home.planRoute') }}</SwButton>
      </RouterLink>
    </SwCard>

    <template v-else>
      <SwCard flush>
        <MapView
          :routes="tripRoutes"
          :origin="points[0]"
          :dest="dest"
          :me="me"
          :glow="insight?.lighting.segments ?? []"
          :pois="insight?.safety_points ?? []"
          follow
          height="300px"
          :label="$t('trip.title')"
        />
      </SwCard>

      <!-- ETA + progress -->
      <SwCard>
        <div class="row row--between">
          <div class="stack eta">
            <span class="text-xs text-muted">{{ $t('trip.eta') }}</span>
            <span class="title-xl">{{ fmt.time(trip.eta) }}</span>
            <span class="text-sm text-muted">{{ remainingText }}</span>
          </div>
          <SpotArt kind="shield" :size="60" />
        </div>
        <WalkProgress :fraction="fraction" :label="$t('trip.progress')" :alert="!!trip.alert" />
        <p class="text-sm dest">{{ trip.dest_label }}</p>
        <div v-if="batteryPct != null || insight" class="row trip-chips">
          <SwChip v-if="batteryPct != null" :tone="batteryLow ? 'danger' : 'muted'" :icon="BatteryLow">
            {{ $t('battery.level', { n: batteryPct }) }}{{ battery.powerSave.value ? ` · ${$t('battery.saving')}` : '' }}
          </SwChip>
          <SwChip v-if="insight" tone="warn">{{ $t('light.chip', { n: insight.lighting.score }) }}</SwChip>
        </div>
      </SwCard>

      <SwCard v-if="offRoute > 60 && trip.status === 'active'" tone="warn">
        <p class="row warn"><AlertTriangle :size="18" aria-hidden="true" />{{ $t('trip.offRoute', { n: offRoute }) }}</p>
      </SwCard>

      <SwCard v-if="tripStore.offline" tone="danger" class="offline">
        <p class="row title-md"><WifiOff :size="20" aria-hidden="true" />{{ $t('lost.demoTitle') }}</p>
        <p class="text-sm">{{ $t('lost.demoSub') }}</p>
        <SwButton variant="secondary" :icon="Wifi" @click="reconnect">{{ $t('lost.reconnect') }}</SwButton>
      </SwCard>

      <SwCard v-if="insight?.safety_points.length">
        <p class="title-md">{{ $t('places.title') }}</p>
        <SafetyPointsList :points="insight.safety_points" />
      </SwCard>

      <!-- Sharing -->
      <SwCard tone="success">
        <ListRow :icon="ShieldCheck" tone="success" :title="$t('trip.on')" :subtitle="sharingText" to="/sharing" />
      </SwCard>

      <!-- Alert raised (no answer / I need help) -->
      <AlertStatus v-if="trip.alert" :alert="trip.alert" @cancel="cancelAlert" />

      <!-- Location source (demo control) -->
      <SwCard v-if="trip.status === 'active'">
        <p class="section-label">{{ $t('trip.source') }}</p>
        <SegmentedControl
          v-model="source"
          :label="$t('trip.source')"
          :options="[
            { value: 'simulate', label: $t('trip.simulate') },
            { value: 'gps', label: $t('trip.gps') },
          ]"
        />
        <template v-if="source === 'simulate'">
          <p class="section-label">{{ $t('trip.speed') }}</p>
          <SegmentedControl
            v-model="speed"
            :label="$t('trip.speed')"
            :options="[
              { value: '1', label: '1×' },
              { value: '5', label: '5×' },
              { value: '20', label: '20×' },
            ]"
          />
        </template>
        <p v-if="gpsDenied" class="text-xs text-muted">{{ $t('trip.gpsDenied') }}</p>
        <SwButton v-if="source === 'simulate'" variant="secondary" size="sm" :icon="paused ? Play : Pause" @click="paused ? startSimulation() : pauseSimulation()">
          {{ paused ? $t('trip.resume') : $t('trip.pause') }}
        </SwButton>
      </SwCard>

      <SwCard v-if="trip.status === 'active' && !trip.alert">
        <p class="section-label">{{ $t('check.demoTitle') }}</p>
        <div class="grid-3 demo-row">
          <button type="button" class="action" @click="demoTrigger('stopped')"><Pause :size="18" aria-hidden="true" /><span>{{ $t('check.demoStop') }}</span></button>
          <button type="button" class="action" @click="demoTrigger('off_route')"><Signpost :size="18" aria-hidden="true" /><span>{{ $t('check.demoOff') }}</span></button>
          <button type="button" class="action" @click="demoTrigger('speed')"><Car :size="18" aria-hidden="true" /><span>{{ $t('check.demoFast') }}</span></button>
          <button type="button" class="action" :disabled="tripStore.offline" @click="demoLost"><WifiOff :size="18" aria-hidden="true" /><span>{{ $t('lost.demo') }}</span></button>
          <button type="button" class="action" :class="{ 'action--on': battery.simulated.value }" @click="toggleLowBattery">
            <BatteryLow :size="18" aria-hidden="true" /><span>{{ battery.simulated.value ? $t('battery.demoOff') : $t('battery.demo') }}</span>
          </button>
        </div>
      </SwCard>

      <RouterLink v-if="trip.status !== 'active' && !arrivedOpen" to="/home" custom v-slot="{ navigate }">
        <SwButton variant="secondary" @click="navigate">{{ $t('tabs.home') }}</SwButton>
      </RouterLink>

      <!-- Actions -->
      <div v-if="trip.status === 'active'" class="actions">
        <SwButton variant="success" :icon="CheckCircle2" @click="arrive">{{ $t('trip.imHome') }}</SwButton>
        <div class="actions__row">
          <RouterLink to="/fake-call" class="action">
            <Phone :size="20" aria-hidden="true" /><span>{{ $t('trip.fakeCall') }}</span>
          </RouterLink>
          <button type="button" class="action" @click="endEarly">{{ $t('trip.endTrip') }}</button>
        </div>
      </div>
    </template>

    <SafetyCheckSheet :check="trip?.status === 'active' ? trip?.check ?? null : null" :busy="answering" @respond="answer" />

    <!-- Arrival + feedback -->
    <BottomSheet v-model:open="arrivedOpen" :label="$t('trip.arrivedTitle')">
      <div class="arrived">
        <SpotArt kind="shield" :size="96" />
        <h2 class="title-lg">{{ $t('trip.arrivedTitle') }}</h2>
        <p class="text-sm text-muted center">
          {{ viewers.length ? $t('trip.arrivedSub', { names: viewers.join(', ') }) : $t('trip.arrivedSubNobody') }}
        </p>
      </div>
      <p class="section-label">{{ $t('trip.rateTitle') }}</p>
      <div class="stars" role="radiogroup" :aria-label="$t('trip.rateTitle')">
        <button
          v-for="n in 5"
          :key="n"
          type="button"
          role="radio"
          class="star"
          :class="{ 'star--on': n <= rating }"
          :aria-checked="n === rating"
          :aria-label="$t('trip.stars', { n })"
          @click="rating = n"
        >
          <Star :size="30" aria-hidden="true" />
        </button>
      </div>
      <p class="section-label">{{ $t('trip.issuesTitle') }}</p>
      <div class="issues">
        <button
          v-for="key in ISSUE_KEYS"
          :key="key"
          type="button"
          class="issue"
          :class="{ 'issue--on': issues.includes(key) }"
          :aria-pressed="issues.includes(key)"
          @click="toggleIssue(key)"
        >
          {{ $t(`trip.issues.${key}`) }}
        </button>
      </div>
      <SwButton :disabled="!rating" @click="submitFeedback">{{ $t('trip.submit') }}</SwButton>
      <SwButton variant="ghost" @click="submitFeedback">{{ $t('trip.skip') }}</SwButton>
    </BottomSheet>
  </main>
</template>

<style scoped>
.empty { align-items: stretch; }
.eta { gap: 2px; }
.dest { font-weight: 700; }
.warn { gap: 10px; color: var(--warn-text); font-weight: 600; }
.actions { display: flex; flex-direction: column; gap: 10px; }
.actions__row { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
/* room for the floating SOS button (bottom right) */
.trip-page { padding-bottom: calc(120px + env(safe-area-inset-bottom)); }
.action {
  min-height: 56px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 4px;
  border-radius: var(--radius-btn);
  border: 0;
  background: var(--surface);
  color: var(--text);
  font-size: 13px;
  font-weight: 700;
}
.demo-row { gap: 8px; }
.action:disabled { opacity: 0.5; }
.action--on { background: color-mix(in srgb, var(--danger) 14%, var(--surface)); color: var(--danger-text); }
.trip-chips { gap: 6px; flex-wrap: wrap; }
.offline { gap: 10px; }
.offline .row { gap: 8px; }
.arrived { display: flex; flex-direction: column; align-items: center; gap: 8px; }
.stars { display: flex; justify-content: center; gap: 6px; }
.star { width: 48px; height: 48px; border: 0; background: none; color: var(--text-faint); display: grid; place-items: center; }
.star--on { color: #f5c451; }
.star--on :deep(svg) { fill: currentColor; }
.issues { display: flex; flex-wrap: wrap; gap: 8px; }
.issue {
  min-height: 38px;
  padding: 0 14px;
  border-radius: var(--radius-pill);
  border: 0;
  background: var(--surface-2);
  color: var(--text);
  font-size: 13px;
  font-weight: 700;
}
.issue--on { background: var(--primary); border-color: var(--primary); color: var(--on-primary); }
</style>
