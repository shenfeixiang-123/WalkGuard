<script setup lang="ts">
// Edit name + home location (search, current location or tap the map). Also the first step after sign-up.
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { Camera, GraduationCap, KeyRound, Loader2, LocateFixed, MapPin, Search, X } from 'lucide-vue-next'
import { api, type Place } from '@/api'
import AvatarEditor from '@/components/AvatarEditor.vue'
import ListRow from '@/components/ListRow.vue'
import MapView from '@/components/MapView.vue'
import PageHeader from '@/components/PageHeader.vue'
import SwButton from '@/components/SwButton.vue'
import SwCard from '@/components/SwCard.vue'
import SwChip from '@/components/SwChip.vue'
import TextField from '@/components/TextField.vue'
import UserAvatar from '@/components/UserAvatar.vue'
import { currentPosition } from '@/composables/geolocation'
import { useSessionStore } from '@/stores/session'
import { useToastStore } from '@/stores/toast'
import type { LatLng } from '@/utils/geo'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const session = useSessionStore()
const toast = useToastStore()

const welcome = computed(() => route.query.welcome === '1')

const name = ref('')
const nameError = ref('')
const home = ref<Place | null>(null)
const saving = ref(false)
const avatarOpen = ref(false)

// Change password (saved on its own, separately from the profile).
const changingPw = ref(false)
const currentPw = ref('')
const nextPw = ref('')
const pwError = ref('')
const pwSaving = ref(false)

async function changePassword() {
  if (pwSaving.value) return
  pwError.value = ''
  pwSaving.value = true
  try {
    await api.changePassword(currentPw.value, nextPw.value)
    cancelPassword()
    toast.show(t('auth.passwordChanged'))
  } catch {
    pwError.value = t('auth.wrongCurrent')
  } finally {
    pwSaving.value = false
  }
}

function cancelPassword() {
  changingPw.value = false
  currentPw.value = ''
  nextPw.value = ''
  pwError.value = ''
}

const query = ref('')
const results = ref<Place[]>([])
const searching = ref(false)
const locating = ref(false)
const locateFailed = ref(false)
let timer: ReturnType<typeof setTimeout> | undefined

const homePoint = computed<LatLng | null>(() => (home.value ? [home.value.lat, home.value.lng] : null))
const changed = computed(() => {
  const u = session.user
  if (!u) return false
  return (
    name.value.trim() !== u.name ||
    (home.value?.label ?? null) !== u.home_label ||
    (home.value?.lat ?? null) !== u.home_lat ||
    (home.value?.lng ?? null) !== u.home_lng
  )
})

onMounted(() => {
  // From Home's "Edit" next to the home address: jump straight to that section.
  if (route.hash === '#home') setTimeout(() => document.getElementById('home')?.scrollIntoView({ block: 'start' }), 50)
  const u = session.user
  if (!u) return
  name.value = u.name
  if (u.home_lat != null && u.home_lng != null) home.value = { label: u.home_label ?? '', lat: u.home_lat, lng: u.home_lng }
})

watch(query, (q) => {
  clearTimeout(timer)
  if (q.trim().length < 2) {
    results.value = []
    searching.value = false
    return
  }
  searching.value = true
  timer = setTimeout(async () => {
    try {
      results.value = (await api.searchPlaces(q.trim())).results
    } catch {
      results.value = []
    } finally {
      searching.value = false
    }
  }, 450)
})

const GENERIC = new Set(['Birmingham', 'West Midlands', 'West Midlands Combined Authority', 'England', 'United Kingdom'])

/** "Lavender Hill, Battersea" rather than the full Nominatim address. */
function shortLabel(place: Place) {
  const parts = (place.detail ?? '').split(',').map((x) => x.trim()).filter((x) => x && !GENERIC.has(x))
  return parts.length ? parts.slice(0, 2).join(', ') : place.label
}

function choose(place: Place) {
  home.value = { label: shortLabel(place), lat: place.lat, lng: place.lng }
  query.value = ''
  results.value = []
}

async function pinAt(point: LatLng) {
  home.value = { label: home.value?.label ?? '', lat: point[0], lng: point[1] }
  try {
    const place = await api.reversePlace(point[0], point[1])
    // Only replace the label if the pin hasn't moved again meanwhile.
    if (home.value && home.value.lat === point[0] && home.value.lng === point[1]) home.value = { ...home.value, label: place.label }
  } catch {
    /* keep coordinates; the user can type a label */
  }
}

async function useMyLocation() {
  locating.value = true
  locateFailed.value = false
  const fix = await currentPosition(8000)
  locating.value = false
  if (!fix) {
    locateFailed.value = true
    return
  }
  await pinAt(fix.point)
}

async function save() {
  nameError.value = name.value.trim() ? '' : t('profileEdit.nameRequired')
  if (nameError.value || saving.value) return
  saving.value = true
  try {
    const updated = await api.updateMe({
      name: name.value.trim(),
      ...(home.value
        ? { home_label: home.value.label.trim() || `${home.value.lat.toFixed(4)}, ${home.value.lng.toFixed(4)}`, home_lat: home.value.lat, home_lng: home.value.lng }
        : {}),
    })
    session.setUser(updated)
    toast.show(t('profileEdit.saved'))
    router.push(welcome.value ? '/home' : '/profile')
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <main class="page">
    <PageHeader :title="welcome ? $t('profileEdit.welcomeTitle') : $t('profileEdit.title')" :back="welcome ? '/home' : '/profile'" />
    <p v-if="welcome" class="text-muted">{{ $t('profileEdit.welcomeSub') }}</p>

    <SwCard>
      <div class="avatar-row">
        <button type="button" class="avatar-btn" :aria-label="$t('avatar.change')" @click="avatarOpen = true">
          <UserAvatar :initial="session.user?.initial ?? '?'" :color="session.user?.avatar_color ?? '#3442B8'" :avatar="session.user?.avatar" :size="76" />
          <span class="avatar-btn__cam" aria-hidden="true"><Camera :size="16" :stroke-width="2.4" /></span>
        </button>
        <SwButton variant="secondary" size="sm" @click="avatarOpen = true">{{ $t('avatar.change') }}</SwButton>
      </div>
      <TextField v-model="name" :label="$t('profileEdit.name')" autocomplete="name" :maxlength="60" :error="nameError" required />
      <div class="stack email">
        <span class="text-xs text-muted">{{ $t('profileEdit.email') }}</span>
        <span class="row email__value">
          {{ session.user?.email }}
          <SwChip v-if="session.user?.uni_verified" tone="success" :icon="GraduationCap">{{ session.user?.university }}</SwChip>
        </span>
        <span class="text-xs text-faint">{{ $t('profileEdit.emailFixed') }}</span>
      </div>
      <template v-if="!welcome">
        <hr class="divider" />
        <ListRow :icon="KeyRound" tone="muted" :title="$t('auth.changePassword')">
          <template #right>
            <SwButton v-if="!changingPw" variant="secondary" size="sm" :block="false" @click="changingPw = true">{{ $t('common.edit') }}</SwButton>
          </template>
        </ListRow>
        <form v-if="changingPw" class="pw-form" @submit.prevent="changePassword">
          <TextField v-model="currentPw" :label="$t('auth.currentPassword')" type="password" autocomplete="current-password" required />
          <TextField v-model="nextPw" :label="$t('auth.newPassword')" type="password" autocomplete="new-password" :minlength="8" :hint="$t('auth.passwordRule')" :error="pwError" required />
          <div class="row">
            <SwButton variant="secondary" size="sm" @click="cancelPassword">{{ $t('common.cancel') }}</SwButton>
            <SwButton type="submit" size="sm" :loading="pwSaving" :disabled="!currentPw || nextPw.length < 8">{{ $t('common.save') }}</SwButton>
          </div>
        </form>
      </template>
    </SwCard>

    <p id="home" class="section-label">{{ $t('profileEdit.home') }}</p>
    <SwCard>
      <p class="text-xs text-muted">{{ $t('profileEdit.homeHint') }}</p>

      <div class="search">
        <Search :size="18" aria-hidden="true" />
        <input
          v-model="query"
          class="search__input"
          type="text"
          inputmode="search"
          enterkeyhint="search"
          autocomplete="off"
          :placeholder="$t('profileEdit.searchHome')"
          :aria-label="$t('profileEdit.searchHome')"
        />
        <button v-if="query" type="button" class="search__clear" :aria-label="$t('common.cancel')" @click="query = ''">
          <X :size="18" aria-hidden="true" />
        </button>
      </div>
      <p v-if="searching" class="text-sm text-muted">{{ $t('route.searching') }}</p>
      <p v-else-if="query.trim().length >= 2 && !results.length" class="text-sm text-muted">{{ $t('route.noResults') }}</p>
      <button v-for="p in results" :key="`${p.lat},${p.lng}`" type="button" class="pick" @click="choose(p)">
        <ListRow :icon="MapPin" tone="info" :title="p.label" :subtitle="p.detail" />
      </button>

      <SwButton variant="secondary" :icon="locating ? Loader2 : LocateFixed" :disabled="locating" @click="useMyLocation">
        {{ locating ? $t('profileEdit.locating') : $t('profileEdit.useLocation') }}
      </SwButton>
      <p v-if="locateFailed" class="text-xs text-muted">{{ $t('profileEdit.noLocation') }}</p>
    </SwCard>

    <SwCard flush>
      <MapView :dest="homePoint" pickable height="220px" :label="$t('profileEdit.home')" @pick="pinAt" />
      <div class="stack pin-info">
        <p class="text-xs text-faint">{{ $t('profileEdit.tapMap') }}</p>
        <TextField v-if="home" v-model="home.label" :label="$t('profileEdit.homeLabel')" :maxlength="120" />
        <p v-else class="text-muted">{{ $t('profileEdit.notSet') }}</p>
      </div>
    </SwCard>

    <SwButton :loading="saving" :disabled="!changed && !welcome" @click="save">
      {{ saving ? $t('profileEdit.saving') : $t('profileEdit.save') }}
    </SwButton>
    <SwButton v-if="welcome" variant="ghost" @click="router.push('/home')">{{ $t('profileEdit.skip') }}</SwButton>
    <AvatarEditor v-model:open="avatarOpen" />
  </main>
</template>

<style scoped>
.pw-form { display: flex; flex-direction: column; gap: 10px; }
.avatar-row { display: flex; align-items: center; gap: 16px; }
.avatar-btn { position: relative; padding: 0; border: 0; background: none; border-radius: 50%; }
.avatar-btn__cam {
  position: absolute;
  right: -2px;
  bottom: -2px;
  width: 30px;
  height: 30px;
  border-radius: 50%;
  display: grid;
  place-items: center;
  background: var(--primary);
  color: var(--on-primary);
  border: 3px solid var(--surface);
}
.email { gap: 4px; }
.email__value { gap: 8px; flex-wrap: wrap; font-size: 15px; font-weight: 600; }
.search {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 0 4px 0 12px;
  border-radius: 16px;
  background: var(--surface);
  border: 2px solid var(--border);
  color: var(--text-muted);
}
.search:focus-within { border-color: var(--primary-text); }
.search__input { flex: 1; min-height: 46px; border: 0; background: none; color: var(--text); font-size: 16px; outline: none; }
.search__clear { width: 40px; height: 40px; border: 0; border-radius: 10px; display: grid; place-items: center; background: none; color: var(--text-muted); }
.pick { display: block; width: 100%; padding: 2px 0; border: 0; background: none; text-align: left; color: var(--text); }
.pin-info { padding: 12px 16px 16px; gap: 10px; }
</style>
