<script setup lang="ts">
// Walk Together: post where you're going, see students heading the same way, invite or accept.
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { GraduationCap, Home as HomeIcon, MapPin, ShieldCheck, Users, X } from 'lucide-vue-next'
import { api, type BuddyOverview, type Place } from '@/api'
import ListRow from '@/components/ListRow.vue'
import SegmentedControl from '@/components/SegmentedControl.vue'
import SwButton from '@/components/SwButton.vue'
import SwCard from '@/components/SwCard.vue'
import SwChip from '@/components/SwChip.vue'
import SpotArt from '@/components/art/SpotArt.vue'
import UserAvatar from '@/components/UserAvatar.vue'
import { useFormat } from '@/composables/format'
import { usePolling } from '@/composables/polling'
import { useSessionStore } from '@/stores/session'

const { t } = useI18n()
const fmt = useFormat()
const router = useRouter()
const session = useSessionStore()

const data = ref<BuddyOverview | null>(null)
const places = ref<Place[]>([])
const fromIdx = ref(0)
const toChoice = ref<'home' | number>('home')
const when = ref<'0' | '15' | '30' | '60'>('15')
const busy = ref(false)

const home = computed<Place | null>(() => {
  const u = session.user
  return u?.home_lat != null && u?.home_lng != null ? { label: u.home_label ?? t('route.home'), lat: u.home_lat, lng: u.home_lng } : null
})
const destOptions = computed<Place[]>(() => places.value.filter((_, i) => i !== fromIdx.value))
const dest = computed<Place | null>(() => (toChoice.value === 'home' ? home.value : destOptions.value[toChoice.value] ?? null))

usePolling(async () => {
  data.value = await api.buddy()
}, 6000)

onMounted(async () => {
  places.value = await api.suggestedPlaces().catch(() => [])
  if (!home.value) toChoice.value = 0
})

function distance(m: number) {
  return m < 1000 ? `${Math.round(m / 10) * 10} m` : `${(m / 1000).toFixed(1)} km`
}

async function post() {
  const origin = places.value[fromIdx.value]
  if (!origin || !dest.value) return
  busy.value = true
  try {
    data.value = await api.postWalk(origin, dest.value, Number(when.value))
  } finally {
    busy.value = false
  }
}

async function cancelWalk() {
  await api.cancelWalk()
  data.value = await api.buddy()
}

async function invite(requestId: number) {
  await api.invite(requestId)
  data.value = await api.buddy()
}

async function withdraw(matchId: number) {
  await api.setMatchStatus(matchId, 'left')
  data.value = await api.buddy()
}

async function answer(matchId: number, accept: boolean) {
  if (accept) {
    await api.acceptInvite(matchId)
    router.push(`/buddy/match/${matchId}`)
  } else {
    await api.declineInvite(matchId)
    data.value = await api.buddy()
  }
}
</script>

<template>
  <main class="page page--tabs">
    <h1 class="title-lg">{{ $t('buddy.title') }}</h1>
    <div class="intro">
      <SpotArt kind="buddies" :size="64" />
      <p class="text-sm">{{ $t('buddy.intro') }}</p>
    </div>

    <template v-if="data && !data.eligible">
      <SwCard class="center-card">
        <SpotArt kind="buddies" :size="80" />
        <p class="title-md center">{{ $t('buddy.notEligible') }}</p>
        <p class="text-sm text-muted center">{{ $t('buddy.notEligibleSub') }}</p>
      </SwCard>
    </template>

    <template v-else-if="data">
      <!-- Ongoing walk -->
      <RouterLink v-if="data.active" :to="`/buddy/match/${data.active.id}`" class="block-link">
        <SwCard tone="success">
          <ListRow :title="$t('buddy.activeWalk', { name: data.active.buddy.name })" :subtitle="$t(`buddy.status.${data.active.status}`)" chevron>
            <template #lead><UserAvatar :initial="data.active.buddy.initial" :color="data.active.buddy.avatar_color" :avatar="data.active.buddy.avatar" :size="40" /></template>
          </ListRow>
        </SwCard>
      </RouterLink>

      <!-- Invitations to me -->
      <template v-if="data.invitations.length">
        <p class="section-label">{{ $t('buddy.invitations') }}</p>
        <SwCard v-for="inv in data.invitations" :key="inv.id" tone="info">
          <ListRow
            :title="$t('buddy.wantsToWalk', { name: inv.buddy.name })"
            :subtitle="`${inv.buddy_request.from_area} → ${inv.buddy_request.to_area} · ${$t('buddy.leavesAt', { time: fmt.time(inv.buddy_request.depart_at) })}`"
          >
            <template #lead><UserAvatar :initial="inv.buddy.initial" :color="inv.buddy.avatar_color" :avatar="inv.buddy.avatar" :size="40" /></template>
          </ListRow>
          <div class="row actions-2">
            <SwButton variant="secondary" size="sm" @click="answer(inv.id, false)">{{ $t('buddy.decline') }}</SwButton>
            <SwButton size="sm" @click="answer(inv.id, true)">{{ $t('buddy.accept') }}</SwButton>
          </div>
        </SwCard>
      </template>

      <!-- No walk posted yet: the form -->
      <template v-if="!data.request && !data.active">
        <SwCard>
          <p class="section-label">{{ $t('buddy.from') }}</p>
          <div class="chips">
            <button
              v-for="(p, i) in places"
              :key="p.label"
              type="button"
              class="pick"
              :class="{ 'pick--on': fromIdx === i }"
              :aria-pressed="fromIdx === i"
              @click="fromIdx = i"
            >
              <MapPin :size="14" aria-hidden="true" />{{ p.label }}
            </button>
          </div>
          <p class="section-label">{{ $t('buddy.to') }}</p>
          <div class="chips">
            <button v-if="home" type="button" class="pick" :class="{ 'pick--on': toChoice === 'home' }" :aria-pressed="toChoice === 'home'" @click="toChoice = 'home'">
              <HomeIcon :size="14" aria-hidden="true" />{{ $t('route.home') }}
            </button>
            <button
              v-for="(p, i) in destOptions"
              :key="p.label"
              type="button"
              class="pick"
              :class="{ 'pick--on': toChoice === i }"
              :aria-pressed="toChoice === i"
              @click="toChoice = i"
            >
              <MapPin :size="14" aria-hidden="true" />{{ p.label }}
            </button>
          </div>
          <p class="section-label">{{ $t('buddy.when') }}</p>
          <SegmentedControl
            v-model="when"
            :label="$t('buddy.when')"
            :options="[
              { value: '0', label: $t('buddy.now') },
              { value: '15', label: '15 min' },
              { value: '30', label: '30 min' },
              { value: '60', label: '60 min' },
            ]"
          />
        </SwCard>
        <SwButton :icon="Users" :loading="busy" :disabled="!dest" @click="post">{{ $t('buddy.find') }}</SwButton>
      </template>

      <!-- Walk posted: suggestions -->
      <template v-else-if="data.request && data.request.status === 'open'">
        <SwCard>
          <ListRow
            :icon="MapPin"
            :title="`${data.request.from_area} → ${data.request.to_area}`"
            :subtitle="$t('buddy.leavesAt', { time: fmt.time(data.request.depart_at) })"
          >
            <template #right>
              <button type="button" class="icon-btn" :aria-label="$t('buddy.cancelWalk')" @click="cancelWalk"><X :size="18" aria-hidden="true" /></button>
            </template>
          </ListRow>
        </SwCard>

        <p class="section-label">{{ $t('buddy.matches') }}</p>
        <SwCard v-if="!data.suggestions.length" class="center-card">
          <span class="radar" aria-hidden="true"><Users :size="22" /></span>
          <p class="text-sm text-muted center">{{ $t('buddy.looking') }}</p>
        </SwCard>
        <SwCard v-for="s in data.suggestions" :key="s.request_id">
          <ListRow :title="s.person.name" :subtitle="`${$t('buddy.toArea', { area: s.to_area })} · ${$t('buddy.leavesAt', { time: fmt.time(s.depart_at) })}`">
            <template #lead><UserAvatar :initial="s.person.initial" :color="s.person.avatar_color" :avatar="s.person.avatar" :size="44" /></template>
            <template #extra>
              <span class="row meta">
                <SwChip v-if="s.person.uni_verified" tone="success" :icon="GraduationCap">{{ s.person.university }}</SwChip>
                <span class="text-xs text-muted">{{ s.start_m < 100 ? $t('buddy.sameStart') : $t('buddy.nearStart', { d: distance(s.start_m) }) }}</span>
              </span>
              <span class="text-xs text-muted">{{ $t('buddy.fromYours', { d: distance(s.end_m) }) }}</span>
            </template>
          </ListRow>
          <SwButton v-if="!s.invited_match_id" size="sm" @click="invite(s.request_id)">{{ $t('buddy.invite') }}</SwButton>
          <div v-else class="row row--between">
            <SwChip tone="info">{{ $t('buddy.invited') }} · {{ $t('buddy.waitingAccept', { name: s.person.name }) }}</SwChip>
            <SwButton variant="ghost" size="sm" :block="false" @click="withdraw(s.invited_match_id)">{{ $t('buddy.withdraw') }}</SwButton>
          </div>
        </SwCard>
      </template>

      <p class="row rules text-xs text-faint"><ShieldCheck :size="14" aria-hidden="true" />{{ $t('buddy.rules') }}</p>
    </template>
  </main>
</template>

<style scoped>
.intro {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 14px 16px 14px 14px;
  border-radius: var(--radius-card);
  background: color-mix(in srgb, var(--lilac) 14%, var(--surface));
}
.intro p { flex: 1; font-weight: 600; line-height: 1.4; }
.block-link { display: block; }
.center-card { align-items: center; padding: 24px 20px; }
.actions-2 { gap: 10px; }
.chips { display: flex; flex-wrap: wrap; gap: 8px; }
.pick {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 38px;
  padding: 0 12px;
  border-radius: var(--radius-pill);
  border: 0;
  background: var(--surface-2);
  color: var(--text);
  font-size: 13px;
  font-weight: 700;
}
.pick--on { background: var(--primary); color: var(--on-primary); }
.icon-btn { width: 40px; height: 40px; border: 0; border-radius: 50%; display: grid; place-items: center; background: transparent; color: var(--text-faint); }
.meta { gap: 8px; flex-wrap: wrap; margin-top: 4px; }
.rules { gap: 8px; align-items: flex-start; }
.rules svg { flex: none; margin-top: 1px; }
.radar {
  width: 52px;
  height: 52px;
  border-radius: 50%;
  display: grid;
  place-items: center;
  background: color-mix(in srgb, var(--primary) 18%, var(--surface));
  color: var(--primary-text);
  animation: radar 1.8s ease-out infinite;
}
@keyframes radar {
  0% { box-shadow: 0 0 0 0 color-mix(in srgb, var(--primary) 45%, transparent); }
  100% { box-shadow: 0 0 0 18px transparent; }
}
@media (prefers-reduced-motion: reduce) { .radar { animation: none; } }
</style>
