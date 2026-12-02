<script setup lang="ts">
// Figma 02 · Home
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { Home as HomeIcon, MapPinned, Navigation, Sunset } from 'lucide-vue-next'
import { api, type Context, type SharingIncoming, type SharingOutgoing, type TripDetail, type WeatherKind } from '@/api'
import SceneArt from '@/components/art/SceneArt.vue'
import SpotArt from '@/components/art/SpotArt.vue'
import ListRow from '@/components/ListRow.vue'
import MapView from '@/components/MapView.vue'
import MiniMap from '@/components/MiniMap.vue'
import SwButton from '@/components/SwButton.vue'
import SwCard from '@/components/SwCard.vue'
import SwChip from '@/components/SwChip.vue'
import UserAvatar from '@/components/UserAvatar.vue'
import WeatherIcon from '@/components/WeatherIcon.vue'
import WeatherSheet from '@/components/WeatherSheet.vue'
import { useFormat } from '@/composables/format'
import { useAppStore } from '@/stores/app'
import { useSessionStore } from '@/stores/session'

const { t } = useI18n()
const fmt = useFormat()
const session = useSessionStore()
const app = useAppStore()

const ctx = ref<Context | null>(null)
const sharingWithMe = ref<SharingIncoming[]>([])
const myTrip = ref<TripDetail | null>(null)
const outgoing = ref<SharingOutgoing | null>(null)
const forecastOpen = ref(false)

const firstName = computed(() => (session.user?.name ?? '').split(' ')[0])
const greeting = computed(() => {
  const h = new Date().getHours()
  const key = h < 12 ? 'home.morning' : h < 18 ? 'home.afternoon' : 'home.evening'
  return t(key, { name: firstName.value })
})

// The scene follows the theme that is actually painted (day / night, or auto at sunrise / sunset),
// so switching the theme by hand always switches the picture too.
const night = computed(() => app.theme === 'dark')

const sunsetSub = computed(() => {
  const m = ctx.value?.sun.minutes_to_sunset
  if (m == null) return ''
  if (m < 0) return t('home.sunsetPassed') // today's sunset has already happened
  if (m < 60) return t('home.inMinutes', { n: m })
  const h = Math.floor(m / 60)
  const rest = m % 60
  return rest ? t('home.inHoursMinutes', { h, m: rest }) : t('home.inHours', { h })
})

const weatherLabel = computed(() => {
  const s = ctx.value?.weather.summary
  return s ? t(`home.weatherKinds.${s}`) : ''
})

const activeShares = computed(() => sharingWithMe.value.filter((s) => s.sharing || s.alert))

// Location sharing summary card (entry to the sharing page).
const viewerPeople = computed(() => (outgoing.value?.people ?? []).filter((p) => p.can_view_trips))
const sharingWithMeCount = computed(() => sharingWithMe.value.filter((s) => s.sharing).length)
// Who can see me: live now / only during Companion Mode / nobody.
const outgoingStatus = computed(() => {
  const o = outgoing.value
  if (!o) return ''
  if (!viewerPeople.value.length || !o.share_during_companion) return t('home.shareOff')
  return o.sharing_now ? t('home.shareLiveNow') : t('home.shareWhenCompanion')
})
// Whose trips I can see: how many are sharing right now.
const incomingStatus = computed(() => {
  if (!sharingWithMe.value.length) return t('home.nobodyYet')
  return sharingWithMeCount.value ? t('home.shareIncoming', { n: sharingWithMeCount.value }) : t('home.noTripsNow')
})

// When auto mode flips at sunrise / sunset (or the theme is changed), refresh the sunset chip too,
// otherwise "in 20 min" / "Sun has set" would be stuck at the time the page was opened.
watch(
  () => app.theme,
  async () => {
    try {
      ctx.value = await api.context()
    } catch {
      /* keep the last values */
    }
  },
)

onMounted(async () => {
  const [c, incoming, mine, out] = await Promise.allSettled([
    api.context(),
    api.sharingIncoming(),
    api.activeTrip(),
    api.sharingOutgoing(),
  ])
  if (c.status === 'fulfilled') ctx.value = c.value
  if (incoming.status === 'fulfilled') sharingWithMe.value = incoming.value
  if (mine.status === 'fulfilled') myTrip.value = mine.value
  if (out.status === 'fulfilled') outgoing.value = out.value
})
</script>

<template>
  <main class="page page--tabs">
    <header class="row row--between">
      <div class="stack greeting">
        <h1 class="title-lg">{{ greeting }}</h1>
        <p class="text-muted text-sm">{{ $t('home.homeAt', { place: session.user?.home_label ?? '—' }) }}</p>
      </div>
      <RouterLink to="/sharing?tab=others" class="bell" :aria-label="$t('sharing.tabOthers')" :title="$t('sharing.tabOthers')">
        <MapPinned :size="21" :stroke-width="2.2" aria-hidden="true" />
        <span v-if="activeShares.length" class="bell__dot" />
      </RouterLink>
    </header>

    <!-- Sunset & weather -->
    <div
      class="weather-btn"
      role="button"
      tabindex="0"
      :aria-label="$t('weather.title')"
      @click="forecastOpen = true"
      @keydown.enter="forecastOpen = true"
      @keydown.space.prevent="forecastOpen = true"
    >
      <div class="hero" :class="{ 'hero--night': night }">
        <SwChip v-if="ctx?.weather.demo" tone="muted" class="hero__demo">{{ $t('common.demoData') }}</SwChip>
        <div class="hero__chips">
          <span class="hero-chip">
            <span class="hero-chip__icon hero-chip__icon--sun"><Sunset :size="15" :stroke-width="2.4" aria-hidden="true" /></span>
            <span class="hero-chip__text">
              <span class="hero-chip__label">{{ $t('home.sunset') }} {{ ctx ? fmt.time(ctx.sun.sunset) : '—' }}</span>
              <span class="hero-chip__sub">{{ sunsetSub }}</span>
            </span>
          </span>
          <span class="hero-chip">
            <span class="hero-chip__icon" :class="ctx?.weather.warning ? 'hero-chip__icon--sun' : 'hero-chip__icon--sky'">
              <WeatherIcon :kind="(ctx?.weather.summary as WeatherKind) ?? 'cloudy'" :day="!night" :size="15" />
            </span>
            <span class="hero-chip__text">
              <span class="hero-chip__label">{{ weatherLabel || $t('home.weather') }}<template v-if="ctx"> · {{ ctx.weather.temperature_c }}°</template></span>
              <span v-if="ctx?.weather.warning" class="hero-chip__sub">{{ $t('home.from', { time: fmt.time(ctx.weather.from) }) }}</span>
            </span>
          </span>
        </div>
        <div class="hero__art"><SceneArt :night="night" compact /></div>
      </div>
    </div>

    <!-- Get home -->
    <SwCard flush>
      <MapView
        v-if="session.user?.home_lat != null && session.user?.home_lng != null"
        :dest="[session.user.home_lat, session.user.home_lng]"
        height="150px"
        :label="$t('home.home')"
      />
      <MiniMap v-else :height="140" />
      <div class="stack get-home">
        <ListRow :title="$t('home.home')" :subtitle="session.user?.home_label ?? ''">
          <template #lead><span class="home-tile" aria-hidden="true"><HomeIcon :size="22" :stroke-width="2.4" /></span></template>
          <template #right><RouterLink to="/profile/edit#home" class="edit">{{ $t('common.edit') }}</RouterLink></template>
        </ListRow>
        <RouterLink to="/route" custom v-slot="{ navigate }">
          <SwButton :icon="Navigation" @click="navigate">{{ $t('home.planRoute') }}</SwButton>
        </RouterLink>
      </div>
    </SwCard>

    <!-- Location sharing, both ways: who can see me, and whose trips I can see. Tap → sharing page. -->
    <RouterLink to="/sharing?tab=others" class="share-entry">
      <SwCard>
        <ListRow :title="$t('sharing.title')" chevron>
          <template #lead><SpotArt kind="pin" :size="48" /></template>
        </ListRow>
        <div class="share-lines">
          <div class="share-line">
            <span class="share-line__label">{{ $t('home.seesMe') }}</span>
            <span class="faces" aria-hidden="true">
              <UserAvatar v-for="p in viewerPeople.slice(0, 4)" :key="p.id" :initial="p.initial" :color="p.avatar_color" :avatar="p.avatar" :size="28" />
              <span v-if="viewerPeople.length > 4" class="faces__more">+{{ viewerPeople.length - 4 }}</span>
            </span>
            <span class="share-line__status" :class="{ 'share-line__status--live': outgoing?.sharing_now }">{{ outgoingStatus }}</span>
          </div>
          <div class="share-line">
            <span class="share-line__label">{{ $t('home.iSee') }}</span>
            <span class="faces" aria-hidden="true">
              <UserAvatar v-for="p in sharingWithMe.slice(0, 4)" :key="p.user_id" :initial="p.initial" :color="p.avatar_color" :avatar="p.avatar" :size="28" :dim="!p.sharing" />
              <span v-if="sharingWithMe.length > 4" class="faces__more">+{{ sharingWithMe.length - 4 }}</span>
            </span>
            <span class="share-line__status" :class="{ 'share-line__status--live': sharingWithMeCount }">{{ incomingStatus }}</span>
          </div>
        </div>
      </SwCard>
    </RouterLink>

    <!-- Someone is sharing a trip with me -->
    <RouterLink v-for="s in activeShares" :key="s.user_id" :to="`/watch/${s.user_id}`" class="share-banner">
      <SwCard :tone="s.alert ? 'danger' : 'success'">
        <ListRow :title="$t('home.sharingWithYou', { name: s.name })" :subtitle="$t('home.eta', { time: fmt.time(s.trip?.eta) })" chevron>
          <template #lead><UserAvatar :initial="s.initial" :color="s.avatar_color" :avatar="s.avatar" :size="36" /></template>
        </ListRow>
      </SwCard>
    </RouterLink>

    <!-- Quick actions (SOS stays one tap away even when Companion Mode is off) -->
    <div class="tiles">
      <RouterLink :to="myTrip ? '/trip' : '/route'" class="tile" :class="{ 'tile--on': myTrip }">
        <SpotArt kind="shield" :size="48" />
        <span class="tile__title">{{ $t('home.companion') }}</span>
        <span class="tile__sub">{{ myTrip ? $t('home.companionOnShort', { time: fmt.time(myTrip.eta) }) : $t('home.companionOff') }}</span>
      </RouterLink>
      <RouterLink to="/fake-call" class="tile">
        <SpotArt kind="phone" :size="48" />
        <span class="tile__title">{{ $t('home.fakeCall') }}</span>
        <span class="tile__sub">{{ $t('home.fakeCallSub') }}</span>
      </RouterLink>
      <RouterLink to="/buddy" class="tile">
        <SpotArt kind="buddies" :size="48" />
        <span class="tile__title">{{ $t('home.buddy') }}</span>
        <span class="tile__sub">{{ $t('home.buddySub') }}</span>
      </RouterLink>
      <RouterLink to="/sos" class="tile tile--sos" :aria-label="$t('home.sosTitle')">
        <span class="sos-disc" aria-hidden="true">SOS</span>
        <span class="tile__title">{{ $t('home.sosTile') }}</span>
        <span class="tile__sub">{{ $t('home.sosTileSub') }}</span>
      </RouterLink>
    </div>
    <WeatherSheet v-model:open="forecastOpen" />
  </main>
</template>

<style scoped>
.greeting { gap: 4px; }
.bell {
  position: relative;
  flex: none;
  width: 44px;
  height: 44px;
  border-radius: 50%;
  display: grid;
  place-items: center;
  background: var(--surface);
  color: var(--primary-text);
}
.bell__dot {
  position: absolute;
  top: 8px;
  right: 9px;
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: var(--success);
  box-shadow: 0 0 0 2.5px var(--surface);
}
.share-banner { display: block; }

/* Hero illustration with sunset / weather chips — tap opens the forecast. */
.weather-btn { display: block; cursor: pointer; border-radius: 28px; }
.weather-btn:focus-visible { outline: 3px solid var(--primary-text); outline-offset: 3px; }
.weather-btn:active { transform: scale(0.99); }
/* Chips sit in a band of sky above the scene, so nothing covers the walker. */
.hero { position: relative; display: flex; flex-direction: column; border-radius: 28px; overflow: hidden; background: #ffe7d6; }
.hero--night { background: #26306e; }
.hero__art { aspect-ratio: 390 / 140; margin-top: -4px; }
.hero__demo { position: absolute; left: 12px; bottom: 12px; z-index: 1; }
.hero__chips { position: relative; z-index: 1; padding: 10px 10px 0; display: flex; gap: 8px; }
.hero-chip {
  flex: 1;
  min-width: 0;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 10px 6px 6px;
  border-radius: 16px;
  background: var(--surface);
}
.hero-chip__icon {
  flex: none;
  width: 28px;
  height: 28px;
  border-radius: 50%;
  display: grid;
  place-items: center;
}
.hero-chip__icon--sun { background: var(--spot-sun); color: var(--warn-text); }
.hero-chip__icon--sky { background: color-mix(in srgb, var(--info) 22%, var(--surface)); color: var(--info-text); }
.hero-chip__text { display: flex; flex-direction: column; min-width: 0; line-height: 1.2; }
.hero-chip__label { font-size: 12.5px; font-weight: 800; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.hero-chip__sub { font-size: 11px; font-weight: 700; color: var(--warn-text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }

.get-home { padding: 16px; }
.home-tile {
  flex: none;
  width: 44px;
  height: 44px;
  border-radius: 14px;
  display: grid;
  place-items: center;
  background: var(--coral);
  color: #fff;
}
.edit { color: var(--primary-text); font-weight: 800; font-size: 15px; }
.share-entry { display: block; }
/* The two rows use the whole card width, lined up with the pin illustration. */
.share-lines { display: flex; flex-direction: column; gap: 6px; padding: 0 4px; }
.share-line { display: flex; align-items: center; gap: 10px; min-height: 30px; }
.share-line__label { flex: none; min-width: 72px; font-size: 13px; font-weight: 700; color: var(--text); }
.faces { display: flex; align-items: center; }
.faces { min-width: 50px; }
.faces :deep(.avatar) { box-shadow: 0 0 0 2.5px var(--surface); margin-right: -6px; }
.faces__more { margin-left: 10px; font-size: 12px; font-weight: 700; color: var(--text-muted); }
.share-line__status { margin-left: auto; font-size: 12px; font-weight: 700; color: var(--text-faint); text-align: right; }
.share-line__status--live { color: var(--success-text); }
.share-line__status--live::before {
  content: '';
  display: inline-block;
  width: 7px;
  height: 7px;
  margin-right: 6px;
  border-radius: 50%;
  background: currentColor;
  vertical-align: 1px;
}


.tiles { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px; }
.tile {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  padding: 12px 4px 12px;
  border-radius: 22px;
  background: var(--surface);
  text-align: center;
}
.tile--on { background: color-mix(in srgb, var(--success) 16%, var(--surface)); }
.tile--sos { background: color-mix(in srgb, var(--danger) 14%, var(--surface)); }
.tile__title { font-size: 13px; font-weight: 800; line-height: 1.2; }
.tile__sub {
  font-size: 11px;
  line-height: 1.3;
  color: var(--text-muted);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.tile--on .tile__sub { color: var(--success-text); font-weight: 700; }
.tile--sos .tile__sub { color: var(--danger-text); font-weight: 700; }
/* Same footprint as the illustrations: a red disc with SOS on a soft ring. */
.sos-disc {
  flex: none;
  width: 48px;
  height: 48px;
  border-radius: 50%;
  display: grid;
  place-items: center;
  background: var(--danger);
  color: #fff;
  font-size: 13px;
  font-weight: 800;
  letter-spacing: 0.06em;
  box-shadow: 0 0 0 4px color-mix(in srgb, var(--danger) 18%, var(--surface));
}
[data-theme='dark'] .sos-disc { color: #1a0f1e; }
</style>
