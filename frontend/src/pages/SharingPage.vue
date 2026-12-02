<script setup lang="ts">
// Figma 19 & 20 · Location sharing — "Who can see me" / "Shared with me"
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { AlertTriangle, Eye, Lock, ShieldCheck } from 'lucide-vue-next'
import { api, type Contact, type SharingIncoming, type SharingOutgoing } from '@/api'
import ListRow from '@/components/ListRow.vue'
import PageHeader from '@/components/PageHeader.vue'
import SegmentedControl from '@/components/SegmentedControl.vue'
import SwButton from '@/components/SwButton.vue'
import SwCard from '@/components/SwCard.vue'
import SwChip from '@/components/SwChip.vue'
import SwToggle from '@/components/SwToggle.vue'
import UserAvatar from '@/components/UserAvatar.vue'
import { useFormat } from '@/composables/format'
import { useSessionStore } from '@/stores/session'
import { useToastStore } from '@/stores/toast'

type Tab = 'me' | 'others'

const { t } = useI18n()
const fmt = useFormat()
const route = useRoute()
const router = useRouter()
const session = useSessionStore()
const toast = useToastStore()

const tab = computed<Tab>({
  get: () => (route.query.tab === 'others' ? 'others' : 'me'),
  set: (v) => router.replace({ query: { tab: v } }),
})

const outgoing = ref<SharingOutgoing | null>(null)
const incoming = ref<SharingIncoming[]>([])
const sharingNow = computed(() => incoming.value.filter((i) => i.sharing || i.alert))
const notSharing = computed(() => incoming.value.filter((i) => !i.sharing && !i.alert))

const duringCompanion = computed({
  get: () => outgoing.value?.share_during_companion ?? true,
  set: async (v: boolean) => {
    await session.updatePrefs({ share_during_companion: v })
    await load()
  },
})

async function load() {
  const [o, i] = await Promise.all([api.sharingOutgoing(), api.sharingIncoming()])
  outgoing.value = o
  incoming.value = i
}

async function setViewer(c: Contact, value: boolean) {
  await api.updateContact(c.id, { can_view_trips: value })
  await load()
}

async function stopAll() {
  outgoing.value = await api.stopAllSharing()
  await session.updatePrefs({}) // refresh cached prefs
  toast.show(t('sharing.stopped'))
}

onMounted(load)
</script>

<template>
  <main class="page">
    <PageHeader :title="$t('sharing.title')" back="/profile" />
    <SegmentedControl
      v-model="tab"
      :label="$t('sharing.title')"
      :options="[
        { value: 'me', label: $t('sharing.tabMe') },
        { value: 'others', label: $t('sharing.tabOthers') },
      ]"
    />

    <!-- Who can see me -->
    <template v-if="tab === 'me' && outgoing">
      <SwCard :tone="outgoing.sharing_now ? 'success' : undefined">
        <ListRow
          :icon="Eye"
          :tone="outgoing.sharing_now ? 'success' : 'muted'"
          :title="outgoing.sharing_now ? $t('sharing.sharingNow') : $t('sharing.notSharing')"
          :subtitle="outgoing.sharing_now ? $t('sharing.sharingNowSub') : $t('sharing.notSharingSub')"
        >
          <template #right>
            <SwChip :tone="outgoing.sharing_now ? 'success' : 'muted'">
              {{ outgoing.sharing_now ? $t('sharing.live') : $t('sharing.off') }}
            </SwChip>
          </template>
        </ListRow>
      </SwCard>

      <p class="section-label">{{ $t('sharing.peopleCanSee') }}</p>
      <SwCard>
        <template v-for="(c, i) in outgoing.people" :key="c.id">
          <hr v-if="i > 0" class="divider" />
          <ListRow :title="c.name" :subtitle="c.can_view_trips ? $t('sharing.duringTrips') : $t('sharing.sosOnly')">
            <template #lead><UserAvatar :initial="c.initial" :color="c.avatar_color" :avatar="c.avatar" :size="36" /></template>
            <template #right>
              <SwToggle :model-value="c.can_view_trips" :label="c.name" @update:model-value="(v: boolean) => setViewer(c, v)" />
            </template>
          </ListRow>
        </template>
      </SwCard>

      <p class="section-label">{{ $t('sharing.whenToShare') }}</p>
      <SwCard>
        <ListRow :icon="ShieldCheck" tone="success" :title="$t('sharing.duringCompanion')" :subtitle="$t('sharing.duringCompanionSub')">
          <template #right><SwToggle v-model="duringCompanion" :label="$t('sharing.duringCompanion')" /></template>
        </ListRow>
        <hr class="divider" />
        <ListRow :icon="AlertTriangle" tone="danger" :title="$t('sharing.whenSos')" :subtitle="$t('sharing.whenSosSub')">
          <template #right><Lock :size="18" class="text-faint" aria-hidden="true" /></template>
        </ListRow>
      </SwCard>

      <SwButton variant="danger-outline" @click="stopAll">{{ $t('sharing.stopAll') }}</SwButton>
      <p class="text-xs text-faint center">{{ $t('sharing.notifiedNote') }}</p>
    </template>

    <!-- Shared with me -->
    <template v-if="tab === 'others'">
      <SwCard class="info">
        <p class="row text-sm text-muted info__text"><Lock :size="18" aria-hidden="true" />{{ $t('sharing.othersInfo') }}</p>
      </SwCard>

      <p v-if="!incoming.length" class="text-muted center">{{ $t('sharing.noOne') }}</p>

      <template v-if="sharingNow.length">
        <p class="section-label">{{ $t('sharing.sharingNowLabel') }}</p>
        <SwCard v-for="s in sharingNow" :key="s.user_id" :tone="s.alert ? 'danger' : 'success'">
          <ListRow
            :to="`/watch/${s.user_id}`"
            :title="s.name"
            :subtitle="$t('sharing.onTheWay', { time: fmt.time(s.trip?.eta) })"
          >
            <template #lead><UserAvatar :initial="s.initial" :color="s.avatar_color" :avatar="s.avatar" :size="44" /></template>
            <template #extra>
              <span class="text-xs text-muted">{{ $t('sharing.updated', { n: fmt.minutesAgo(s.trip?.last_location?.recorded_at) }) }}</span>
            </template>
            <template #right>
              <SwChip v-if="s.alert" tone="danger" solid>SOS</SwChip>
              <SwChip v-else tone="success">{{ $t('sharing.live') }}</SwChip>
            </template>
          </ListRow>
        </SwCard>
      </template>

      <template v-if="notSharing.length">
        <p class="section-label">{{ $t('sharing.notSharingLabel') }}</p>
        <SwCard>
          <template v-for="(s, i) in notSharing" :key="s.user_id">
            <hr v-if="i > 0" class="divider" />
            <ListRow :title="s.name" :subtitle="$t('sharing.nobodyNow')" dim>
              <template #lead><UserAvatar :initial="s.initial" :color="s.avatar_color" :avatar="s.avatar" :size="36" dim /></template>
            </ListRow>
          </template>
        </SwCard>
      </template>

      <p class="text-xs text-faint center">{{ $t('sharing.autoStop') }}</p>
    </template>
  </main>
</template>

<style scoped>
.info { background: var(--surface-2); box-shadow: none; }
.info__text { align-items: flex-start; gap: 10px; }
.info__text svg { flex: none; margin-top: 1px; }
</style>
