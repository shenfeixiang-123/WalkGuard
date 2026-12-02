<script setup lang="ts">
// Figma 03 · Route options — real walking routes ranked by police.uk street crime.
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { Clock, Footprints, Home as HomeIcon, Lightbulb, Loader2, LocateFixed, MapPin, Scale, Search, ShieldCheck, Sunset, X } from 'lucide-vue-next'
import { api, type Place, type PlannedRoute, type RouteInsights, type RouteLighting, type TripDetail } from '@/api'
import IconBadge from '@/components/IconBadge.vue'
import ListRow from '@/components/ListRow.vue'
import MapView from '@/components/MapView.vue'
import SwButton from '@/components/SwButton.vue'
import SwCard from '@/components/SwCard.vue'
import SwChip from '@/components/SwChip.vue'
import SwToggle from '@/components/SwToggle.vue'
import SafetyPointsList from '@/components/SafetyPointsList.vue'
import { currentPosition } from '@/composables/geolocation'
import { useFormat } from '@/composables/format'
import { useSessionStore } from '@/stores/session'
import { storeToRefs } from 'pinia'
import { useRoutePlannerStore } from '@/stores/routePlanner'
import { useToastStore } from '@/stores/toast'
import { useTripStore } from '@/stores/trip'
import { inServiceArea, type MapRoute } from '@/utils/geo'

const { t } = useI18n()
const fmt = useFormat()
const router = useRouter()
const session = useSessionStore()
const tripStore = useTripStore()
const toast = useToastStore()

// Kept in a store so coming back to this page shows the same routes without planning again.
const planner = useRoutePlannerStore()
const { origin, originIsDemo, dest, plan, selectedId, crime, insights, showCrime, showLight } = storeToRefs(planner)
const planning = ref(false)
const failed = ref(false)
const starting = ref(false)
const activeTrip = ref<TripDetail | null>(null)

// crime heat map
const crimeLoading = ref(false)
const heat = computed(() => (showCrime.value && crime.value ? crime.value.cells : []))

// street lighting + safety points for every route (OpenStreetMap via the backend)
const insightsLoading = ref(false)
let insightsRequest = 0
let insightsRetry: ReturnType<typeof setTimeout> | undefined
const lightingOf = (r: PlannedRoute) => insights.value?.routes[r.id]?.lighting ?? null
const breakdown = (l: RouteLighting) => t('light.breakdown', { lit: l.lit, likely: l.likely, dark: l.dark, unknown: l.unknown })
const selectedInsight = computed(() => (selected.value ? insights.value?.routes[selected.value.id] ?? null : null))
const glow = computed(() => (showLight.value && selectedInsight.value ? selectedInsight.value.lighting.segments : []))
const safetyPoints = computed(() => selectedInsight.value?.safety_points ?? [])

// Once the street lighting is known, add the best-lit route as its own card (or flag the route
// that already is the best-lit one).
function applyLitRoute(result: RouteInsights) {
  if (!plan.value) return
  const had = plan.value.routes.some((r) => r.kind === 'lit')
  const base: PlannedRoute[] = plan.value.routes.filter((r) => r.kind !== 'lit').map((r) => ({ ...r, lit_pick: r.id === result.lit_pick }))
  if (result.lit_route) {
    const best = Math.min(...base.map((r) => r.crimes_per_km || 0.1)) || 0.1
    const ratio = (result.lit_route.crimes_per_km || 0.1) / best
    const lit: PlannedRoute = { ...result.lit_route, crime_level: ratio <= 1.15 ? 'low' : ratio <= 1.6 ? 'medium' : 'high' }
    const at = base.findIndex((r) => r.kind === 'safety') + 1
    base.splice(at, 0, lit)
    if (!had) toast.show(t('route.litFound'))
  } else if (selectedId.value === 'lit') {
    selectedId.value = base.find((r) => r.recommended)?.id ?? base[0]?.id ?? null
  }
  plan.value = { ...plan.value, routes: base }
}

async function loadInsights(retry = false) {
  const routes = (plan.value?.routes ?? []).filter((r) => r.kind !== 'lit')
  clearTimeout(insightsRetry)
  if (!routes.length || !origin.value || !dest.value) return
  const request = ++insightsRequest
  insightsLoading.value = !retry && !insights.value
  try {
    const result = await api.routeInsights(
      routes.map((r) => ({ id: r.id, points: r.points })),
      { origin: { lat: origin.value.lat, lng: origin.value.lng }, dest: { lat: dest.value.lat, lng: dest.value.lng } },
    )
    if (request !== insightsRequest) return
    insights.value = result
    applyLitRoute(result)
    // Map data still arriving in the background (busy servers): quietly ask once more.
    if (!retry && (result.partial || result.source === 'demo')) insightsRetry = setTimeout(() => loadInsights(true), 10000)
  } catch {
    if (request === insightsRequest) insights.value = null
  } finally {
    if (request === insightsRequest) insightsLoading.value = false
  }
}

// "Walk 4 more minutes, lighting 60% → 90%": the selected route against the fastest one
// (or, when the fastest is selected, against the recommended one).
const comparison = computed(() => {
  const routes = plan.value?.routes ?? []
  const sel = selected.value
  if (!sel || routes.length < 2) return null
  const fastest = routes.reduce((a, b) => (b.duration_s < a.duration_s ? b : a))
  const base = sel.id === fastest.id ? routes.find((r) => r.recommended && r.id !== sel.id) ?? routes.find((r) => r.id !== sel.id)! : fastest
  const parts: string[] = []
  const dMin = Math.round((sel.duration_s - base.duration_s) / 60)
  const name = t(`route.kinds.${base.kind}`)
  parts.push(
    Math.abs(dMin) < 1
      ? t('route.cmp.timeSame', { base: name })
      : dMin > 0
        ? t('route.cmp.timeMore', { base: name, d: fmt.duration(dMin) })
        : t('route.cmp.timeLess', { base: name, d: fmt.duration(-dMin) }),
  )
  const a = lightingOf(base)?.score
  const b = lightingOf(sel)?.score
  if (a != null && b != null) {
    parts.push(Math.abs(b - a) < 3 ? t('route.cmp.lightSame', { b }) : b > a ? t('route.cmp.lightUp', { a, b }) : t('route.cmp.lightDown', { a, b }))
  }
  if (base.crimes !== sel.crimes) {
    parts.push(sel.crimes < base.crimes ? t('route.cmp.crimeDown', { a: base.crimes, b: sel.crimes }) : t('route.cmp.crimeUp', { a: base.crimes, b: sel.crimes }))
  }
  return parts.join(t('route.cmp.sep'))
})
// The crime layer waits 0.3 s after new routes, so the route lines appear first.
const CRIME_DELAY_MS = 300
let crimeTimer: ReturnType<typeof setTimeout> | undefined
let crimeRequest = 0

// search panel: which field is being edited
const editing = ref<'from' | 'to' | null>(null)
const query = ref('')
const results = ref<Place[]>([])
const suggestions = ref<Place[]>([])
const searching = ref(false)
let searchTimer: ReturnType<typeof setTimeout> | undefined

const selected = computed(() => plan.value?.routes.find((r) => r.id === selectedId.value) ?? null)

const mapRoutes = computed<MapRoute[]>(() =>
  (plan.value?.routes ?? []).map((r) => ({ id: r.id, points: r.points, active: r.id === selectedId.value })),
)

const homePlace = computed<Place | null>(() => {
  const u = session.user
  return u?.home_lat != null && u?.home_lng != null ? { label: t('route.home'), detail: u.home_label ?? '', lat: u.home_lat, lng: u.home_lng } : null
})

function arrival(route: PlannedRoute) {
  return new Date(Date.now() + route.duration_s * 1000).toISOString()
}

const arrivesAfterSunset = computed(() => {
  const sunset = plan.value?.sun.sunset
  if (!selected.value || !sunset) return false
  return plan.value?.sun.is_dark || new Date(arrival(selected.value)) > new Date(sunset)
})

function km(m: number) {
  return (m / 1000).toFixed(1)
}

async function locate() {
  const fix = await currentPosition()
  if (fix && inServiceArea(fix.point)) {
    origin.value = { label: t('route.currentLocation'), lat: fix.point[0], lng: fix.point[1] }
    originIsDemo.value = false
  } else {
    // Not in Birmingham (or no permission): start from campus so the demo still makes sense.
    const [campus] = suggestions.value.length ? suggestions.value : await api.suggestedPlaces()
    origin.value = campus
    originIsDemo.value = true
  }
}

function loadCrimeLater() {
  clearTimeout(crimeTimer)
  crimeTimer = setTimeout(() => {
    if (showCrime.value) loadCrime()
  }, CRIME_DELAY_MS)
}

async function loadCrime() {
  clearTimeout(crimeTimer)
  const request = ++crimeRequest
  const all = (plan.value?.routes ?? []).flatMap((r) => r.points)
  if (!all.length) return
  const pad = 0.003 // ~300 m around the routes
  const box = {
    south: Math.min(...all.map((p) => p[0])) - pad,
    north: Math.max(...all.map((p) => p[0])) + pad,
    west: Math.min(...all.map((p) => p[1])) - pad * 1.6,
    east: Math.max(...all.map((p) => p[1])) + pad * 1.6,
  }
  crimeLoading.value = true
  try {
    const grid = await api.crimeGrid(box)
    if (request === crimeRequest) crime.value = grid // ignore answers for routes planned before
  } catch {
    if (request === crimeRequest) crime.value = null
  } finally {
    if (request === crimeRequest) crimeLoading.value = false
  }
}

onBeforeUnmount(() => {
  clearTimeout(crimeTimer)
  clearTimeout(insightsRetry)
})

watch(showCrime, (on) => {
  if (on && !crime.value) loadCrime()
})

async function planRoutes() {
  if (!origin.value || !dest.value) return
  planning.value = true
  failed.value = false
  try {
    plan.value = await api.planRoutes(origin.value, dest.value)
    selectedId.value = plan.value.routes.find((r) => r.recommended)?.id ?? plan.value.routes[0]?.id ?? null
    crime.value = null
    crimeRequest++ // drop any crime answer still on its way for the previous routes
    crimeLoading.value = false
    if (showCrime.value) loadCrimeLater()
    insights.value = null
    loadInsights()
  } catch {
    failed.value = true
    plan.value = null
  } finally {
    planning.value = false
  }
}

function openSearch(field: 'from' | 'to') {
  editing.value = field
  query.value = ''
  results.value = []
}

function choose(place: Place, isDemo = false) {
  if (editing.value === 'from') {
    origin.value = place
    originIsDemo.value = isDemo
  } else {
    dest.value = place
  }
  editing.value = null
}

async function useMyLocation() {
  editing.value = null
  await locate()
}

watch(query, (q) => {
  clearTimeout(searchTimer)
  if (q.trim().length < 2) {
    results.value = []
    return
  }
  searching.value = true
  searchTimer = setTimeout(async () => {
    try {
      results.value = (await api.searchPlaces(q.trim())).results
    } catch {
      results.value = []
    } finally {
      searching.value = false
    }
  }, 450) // Nominatim asks for no more than one request per second
})

watch(
  () => [origin.value?.lat, origin.value?.lng, dest.value?.lat, dest.value?.lng],
  () => planRoutes(),
)

async function startCompanion() {
  const route = selected.value
  if (!route || !origin.value || !dest.value) return
  starting.value = true
  try {
    const started = await api.startTrip({
      origin: { label: origin.value.label, lat: origin.value.lat, lng: origin.value.lng },
      dest: { label: dest.value.detail || dest.value.label, lat: dest.value.lat, lng: dest.value.lng },
      route_kind: route.kind,
      points: route.points,
      distance_m: route.distance_m,
      duration_s: route.duration_s,
    })
    tripStore.set(started)
    router.push({ path: '/trip', query: originIsDemo.value ? { demo: '1' } : {} })
  } finally {
    starting.value = false
  }
}

onMounted(async () => {
  api.activeTrip().then((trip) => (activeTrip.value = trip)).catch(() => {})
  const userId = session.user?.id
  if (planner.hasPlanFor(userId)) {
    // Back on this page: show the routes we already have; finish anything that was still loading.
    api.suggestedPlaces().then((list) => (suggestions.value = list)).catch(() => {})
    if (!insights.value) loadInsights()
    if (showCrime.value && !crime.value) loadCrimeLater()
    // Home moved in the profile since then: that is a new destination, so plan again.
    const home = homePlace.value
    if (home && dest.value?.label === home.label && (dest.value.lat !== home.lat || dest.value.lng !== home.lng)) dest.value = home
    return
  }
  planner.reset(userId ?? null)
  suggestions.value = await api.suggestedPlaces().catch(() => [])
  dest.value = homePlace.value
  if (!dest.value) editing.value = 'to'
  await locate()
})
</script>

<template>
  <main class="page page--tabs route-page">
    <h1 class="title-lg">{{ $t('route.title') }}</h1>

    <RouterLink v-if="activeTrip" to="/trip" class="resume">
      <SwCard tone="success">
        <ListRow :icon="ShieldCheck" tone="success" :title="$t('route.activeTrip')" :subtitle="$t('home.eta', { time: fmt.time(activeTrip.eta) })">
          <template #right><SwChip tone="success">{{ $t('route.resume') }}</SwChip></template>
        </ListRow>
      </SwCard>
    </RouterLink>

    <!-- From / To -->
    <SwCard class="ends">
      <button type="button" class="end" @click="openSearch('from')">
        <span class="end__dot end__dot--from" aria-hidden="true" />
        <span class="end__text">
          <span class="end__label">{{ $t('route.from') }}</span>
          <span class="end__value">{{ origin?.label ?? '…' }}</span>
        </span>
        <SwChip v-if="originIsDemo" tone="warn">{{ $t('route.demoStart') }}</SwChip>
        <span class="end__change">{{ $t('route.change') }}</span>
      </button>
      <hr class="divider" />
      <button type="button" class="end" @click="openSearch('to')">
        <span class="end__dot end__dot--to" aria-hidden="true"><HomeIcon :size="12" /></span>
        <span class="end__text">
          <span class="end__label">{{ $t('route.to') }}</span>
          <span class="end__value">{{ dest ? (dest.detail ? `${dest.label} · ${dest.detail}` : dest.label) : $t('route.noHome') }}</span>
        </span>
        <span class="end__change">{{ $t('route.change') }}</span>
      </button>
    </SwCard>

    <!-- Search panel -->
    <SwCard v-if="editing" class="search">
      <div class="search__box">
        <Search :size="18" aria-hidden="true" />
        <input
          v-model="query"
          class="search__input"
          type="text"
          inputmode="search"
          enterkeyhint="search"
          autocomplete="off"
          :placeholder="$t('route.searchPlaceholder')"
          :aria-label="$t('route.searchPlaceholder')"
          autofocus
        />
        <button type="button" class="search__close" :aria-label="$t('common.cancel')" @click="editing = null">
          <X :size="18" aria-hidden="true" />
        </button>
      </div>
      <p v-if="searching" class="text-sm text-muted">{{ $t('route.searching') }}</p>
      <p v-else-if="query.trim().length >= 2 && !results.length" class="text-sm text-muted">{{ $t('route.noResults') }}</p>
      <template v-if="results.length">
        <button v-for="p in results" :key="`${p.lat},${p.lng}`" type="button" class="pick" @click="choose(p)">
          <ListRow :icon="MapPin" tone="info" :title="p.label" :subtitle="p.detail" />
        </button>
      </template>
      <template v-else-if="!query">
        <button v-if="editing === 'from'" type="button" class="pick" @click="useMyLocation">
          <ListRow :icon="LocateFixed" tone="info" :title="$t('route.currentLocation')" />
        </button>
        <button v-if="editing === 'to' && homePlace" type="button" class="pick" @click="choose(homePlace)">
          <ListRow :icon="HomeIcon" tone="primary" :title="$t('route.home')" :subtitle="homePlace.detail" />
        </button>
        <p class="section-label">{{ $t('route.quickPicks') }}</p>
        <button v-for="p in suggestions" :key="p.label" type="button" class="pick" @click="choose(p, editing === 'from')">
          <ListRow :icon="MapPin" tone="muted" :title="p.label" :subtitle="p.detail" />
        </button>
      </template>
    </SwCard>

    <!-- Map + routes -->
    <template v-else>
      <SwCard flush>
        <MapView
          :routes="mapRoutes"
          :heat="heat"
          :glow="glow"
          :pois="safetyPoints"
          :origin="origin ? [origin.lat, origin.lng] : null"
          :dest="dest ? [dest.lat, dest.lng] : null"
          height="260px"
          :label="$t('route.title')"
          @select="(id) => (selectedId = id)"
        />
      </SwCard>

      <SwCard v-if="plan" class="legend">
        <div class="row row--between">
          <span class="title-md">{{ $t('crime.layer') }}</span>
          <SwToggle v-model="showCrime" :label="$t('crime.layer')" />
        </div>
        <template v-if="showCrime">
          <p v-if="crimeLoading" class="text-sm text-muted">{{ $t('crime.loading') }}</p>
          <template v-else-if="crime">
            <div class="scale" aria-hidden="true">
              <span class="text-xs text-muted">{{ $t('crime.low') }}</span>
              <span class="swatch swatch--1" /><span class="swatch swatch--2" />
              <span class="swatch swatch--3" /><span class="swatch swatch--4" />
              <span class="text-xs text-muted">{{ $t('crime.high') }}</span>
            </div>
            <p class="text-xs text-muted">
              {{ crime.source === 'police.uk' ? $t('crime.summary', { n: crime.total, month: crime.month ?? '' }) : $t('crime.demo') }}
              {{ crime.partial ? $t('crime.partial') : '' }}
            </p>
            <p class="text-xs text-faint">{{ $t('crime.cellHint', { m: crime.cell_m }) }}</p>
          </template>
        </template>
        <hr class="divider" />
        <div class="row row--between">
          <span class="title-md">{{ $t('light.layer') }}</span>
          <SwToggle v-model="showLight" :label="$t('light.layer')" />
        </div>
        <template v-if="showLight">
          <p v-if="insightsLoading" class="text-sm text-muted">{{ $t('light.loading') }}</p>
          <template v-else-if="insights">
            <div class="light-legend" aria-hidden="true">
              <span><i class="glow glow--lit" />{{ $t('light.lit') }}</span>
              <span><i class="glow glow--likely" />{{ $t('light.likely') }}</span>
              <span><i class="glow glow--dark" />{{ $t('light.dark') }}</span>
            </div>
            <p class="text-xs text-muted">
              {{ insights.source === 'osm' ? $t('light.source') : $t('light.demo') }}{{ insights.partial ? ` ${$t('light.partial')}` : '' }}
            </p>
          </template>
        </template>
      </SwCard>

      <SwCard v-if="planning" class="center-card">
        <Loader2 class="spin" :size="22" aria-hidden="true" />
        <p class="text-muted">{{ $t('route.planning') }}</p>
      </SwCard>

      <SwCard v-else-if="failed" tone="danger">
        <p>{{ $t('route.failed') }}</p>
        <SwButton variant="secondary" @click="planRoutes">{{ $t('common.retry') }}</SwButton>
      </SwCard>

      <template v-else-if="plan">
        <div class="routes" role="radiogroup" :aria-label="$t('route.title')">
          <button
            v-for="r in plan.routes"
            :key="r.id"
            type="button"
            role="radio"
            class="route"
            :class="{ 'route--active': r.id === selectedId, 'route--lit': r.kind === 'lit' }"
            :aria-checked="r.id === selectedId"
            @click="selectedId = r.id"
          >
            <IconBadge
              class="route__icon"
              :icon="r.kind === 'safety' ? ShieldCheck : r.kind === 'lit' ? Lightbulb : r.kind === 'fastest' ? Clock : Footprints"
              :tone="r.kind === 'safety' ? 'success' : r.kind === 'lit' ? 'warn' : r.kind === 'fastest' ? 'primary' : 'info'"
              :size="40"
            />
            <span class="route__name">
              <span class="title-md">{{ $t(`route.kinds.${r.kind}`) }}</span>
              <SwChip v-if="r.recommended" tone="success" solid>{{ $t('route.recommended') }}</SwChip>
            </span>
            <strong class="route__time">{{ fmt.duration(r.duration_s / 60) }}</strong>
            <span class="route__meta text-sm text-muted">
              {{ $t('route.km', { n: km(r.distance_m) }) }} · {{ $t('route.arrive', { time: fmt.time(arrival(r)) }) }}
            </span>
            <span class="route__chips">
              <SwChip
                :tone="r.crime_level === 'low' ? 'success' : r.crime_level === 'medium' ? 'warn' : 'danger'"
                :title="$t('route.incidents', { n: r.crimes })"
              >
                {{ $t('route.incidentChip', { n: r.crimes, level: $t(`route.levelsShort.${r.crime_level}`) }) }}
              </SwChip>
              <SwChip v-if="lightingOf(r)" class="light-chip" :title="breakdown(lightingOf(r)!)">
                <Lightbulb :size="13" :stroke-width="2.6" aria-hidden="true" />{{ $t('light.chip', { n: lightingOf(r)!.score }) }}
              </SwChip>
              <SwChip v-else-if="insightsLoading" tone="muted">{{ $t('light.chipLoading') }}</SwChip>
              <SwChip v-if="r.lit_pick" tone="warn">{{ $t('route.litPick') }}</SwChip>
            </span>
          </button>
          <div v-if="insightsLoading && !plan.routes.some((r) => r.kind === 'lit')" class="route route--pending" aria-live="polite">
            <Loader2 class="spin" :size="18" aria-hidden="true" />
            <span class="text-sm text-muted">{{ $t('route.litSearching') }}</span>
          </div>
        </div>

        <SwCard v-if="comparison" class="compare">
          <p class="row compare__row text-sm">
            <span class="compare__icon" aria-hidden="true"><Scale :size="17" :stroke-width="2.4" /></span>
            <span>{{ comparison }}</span>
          </p>
          <p v-if="selectedInsight" class="text-xs text-muted">
            {{ breakdown(selectedInsight.lighting) }}
          </p>
        </SwCard>

        <SwCard v-if="selectedInsight">
          <p class="title-md">{{ $t('places.title') }}</p>
          <SafetyPointsList v-if="safetyPoints.length" :points="safetyPoints" />
          <p v-else class="text-sm text-muted">{{ $t('places.none') }}</p>
        </SwCard>

        <SwCard v-if="arrivesAfterSunset" tone="warn">
          <p class="row sunset text-sm"><Sunset :size="18" aria-hidden="true" />{{ $t('route.afterSunset', { time: fmt.time(plan.sun.sunset) }) }}</p>
        </SwCard>

        <SwButton :icon="ShieldCheck" :loading="starting" :disabled="!selected" @click="startCompanion">
          {{ starting ? $t('route.starting') : $t('route.start') }}
        </SwButton>

        <p class="text-xs text-faint center">
          {{
            plan.crime_source === 'police.uk' && plan.route_source === 'osrm'
              ? $t('route.crimeSource', { month: plan.crime_month ?? '' })
              : $t('route.demoSource')
          }}
        </p>
      </template>
    </template>
  </main>
</template>

<style scoped>
.resume { display: block; }
.ends { gap: 8px; }
.end {
  display: flex;
  align-items: center;
  gap: 12px;
  min-height: 48px;
  padding: 0;
  border: 0;
  background: none;
  color: var(--text);
  text-align: left;
}
.end__dot { flex: none; width: 16px; height: 16px; border-radius: 50%; display: grid; place-items: center; }
.end__dot--from { background: #fff; border: 4px solid var(--primary); }
.end__dot--to { width: 22px; height: 22px; background: var(--primary); color: #fff; }
.end__text { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.end__label { font-size: 12px; color: var(--text-muted); }
.end__value { font-size: 15px; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.end__change { color: var(--primary-text); font-size: 14px; font-weight: 800; flex: none; }

.search { gap: 10px; }
.search__box {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 0 4px 0 12px;
  border-radius: 16px;
  background: var(--surface);
  border: 2px solid var(--border);
  color: var(--text-muted);
}
.search__box:focus-within { border-color: var(--primary-text); }
.search__input { flex: 1; min-height: 46px; border: 0; background: none; color: var(--text); font-size: 16px; outline: none; }
.search__close { width: 40px; height: 40px; border: 0; border-radius: 10px; display: grid; place-items: center; background: none; color: var(--text-muted); }
.pick { display: block; width: 100%; padding: 2px 0; border: 0; background: none; text-align: left; color: var(--text); }

.center-card { align-items: center; padding: 24px; }
.spin { animation: spin 1s linear infinite; color: var(--primary-text); }
@keyframes spin { to { transform: rotate(360deg); } }

.routes { display: flex; flex-direction: column; gap: 10px; }
.route {
  display: grid;
  grid-template-columns: 40px minmax(0, 1fr) auto;
  column-gap: 12px;
  row-gap: 4px;
  align-items: center;
  padding: 12px 14px;
  border-radius: 22px;
  border: 2.5px solid transparent;
  background: var(--surface);
  color: var(--text);
  text-align: left;
}
.route--active { border-color: var(--primary); }
/* The best-lit route arrives a moment later: slide it in. */
.route--lit { animation: route-in 0.45s cubic-bezier(0.22, 0.8, 0.24, 1); }
@keyframes route-in {
  from { opacity: 0; transform: translateY(-8px) scale(0.98); }
  to { opacity: 1; transform: none; }
}
.route--pending {
  display: flex;
  align-items: center;
  gap: 10px;
  border: 2.5px dashed var(--border);
  background: transparent;
}
.route__icon { grid-row: 1 / 3; align-self: start; margin-top: 2px; }
.route__name { display: flex; align-items: center; gap: 8px; min-width: 0; }
.route__name .title-md { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.route__time { font-size: 19px; font-weight: 800; letter-spacing: -0.01em; white-space: nowrap; justify-self: end; }
.route__meta { grid-column: 2 / 4; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.route__chips { grid-column: 2 / 4; display: flex; flex-wrap: wrap; gap: 6px; margin-top: 2px; }
.light-chip { background: color-mix(in srgb, #f5c451 30%, var(--surface)); color: var(--warn-text); }
.compare { gap: 6px; }
.compare__row { align-items: flex-start; gap: 10px; font-weight: 600; line-height: 1.45; }
.compare__icon {
  flex: none;
  width: 30px;
  height: 30px;
  border-radius: 50%;
  display: grid;
  place-items: center;
  background: color-mix(in srgb, var(--primary) 14%, var(--surface));
  color: var(--primary-text);
}
.light-legend { display: flex; flex-wrap: wrap; gap: 14px; font-size: 12px; color: var(--text-muted); }
.light-legend span { display: inline-flex; align-items: center; gap: 6px; }
.glow { display: inline-block; width: 22px; height: 8px; border-radius: 4px; }
.glow--lit { background: color-mix(in srgb, var(--glow) 80%, transparent); box-shadow: 0 0 6px var(--glow); }
.glow--likely { background: color-mix(in srgb, var(--glow) 38%, transparent); }
.glow--dark { background: repeating-linear-gradient(90deg, #5b5f7a 0 3px, transparent 3px 7px); }
.legend { gap: 8px; }
.scale { display: flex; align-items: center; gap: 6px; }
.swatch { flex: 1; height: 10px; border-radius: 3px; }
.swatch--1 { background: rgba(250, 204, 21, 0.45); }
.swatch--2 { background: rgba(251, 146, 60, 0.6); }
.swatch--3 { background: rgba(239, 68, 68, 0.7); }
.swatch--4 { background: rgba(153, 27, 27, 0.85); }
.sunset { gap: 10px; align-items: flex-start; color: var(--warn-text); font-weight: 600; }
.sunset svg { flex: none; margin-top: 1px; }
</style>
