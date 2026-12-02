<script setup lang="ts">
// Figma 18 · Trips & privacy
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { Clock, History, Trash2 } from 'lucide-vue-next'
import { api, type Trip } from '@/api'
import ListRow from '@/components/ListRow.vue'
import PageHeader from '@/components/PageHeader.vue'
import SwButton from '@/components/SwButton.vue'
import SwCard from '@/components/SwCard.vue'
import SwChip from '@/components/SwChip.vue'
import { useFormat } from '@/composables/format'
import { useSessionStore } from '@/stores/session'
import { useToastStore } from '@/stores/toast'

const { t } = useI18n()
const fmt = useFormat()
const session = useSessionStore()
const toast = useToastStore()

const trips = ref<Trip[]>([])
const loaded = ref(false)

function summary(trip: Trip) {
  const parts = [
    `${trip.origin_label} → ${trip.dest_label}`,
    t(`trips.kinds.${trip.route_kind}`),
    fmt.duration(fmt.minutesBetween(trip.started_at, trip.ended_at ?? trip.eta)),
  ]
  if (trip.safety_checks) parts.push(t('trips.checks', { n: trip.safety_checks }))
  return parts.join(' · ')
}

async function load() {
  trips.value = await api.trips()
  loaded.value = true
}

async function deleteAll() {
  if (!window.confirm(t('trips.deleteConfirm'))) return
  await api.deleteMyData()
  toast.show(t('trips.deleted'))
  await load()
}

onMounted(load)
</script>

<template>
  <main class="page">
    <PageHeader :title="$t('trips.title')" back="/profile" />

    <p class="section-label">{{ $t('trips.recent') }}</p>
    <SwCard>
      <p v-if="loaded && !trips.length" class="text-muted">{{ $t('trips.none') }}</p>
      <template v-for="(trip, i) in trips" :key="trip.id">
        <hr v-if="i > 0" class="divider" />
        <ListRow :icon="History" :title="fmt.dateTime(trip.started_at)" :subtitle="summary(trip)">
          <template #right>
            <SwChip v-if="trip.rating" tone="success">{{ $t('trips.rated', { n: trip.rating }) }}</SwChip>
            <SwChip v-else-if="trip.status !== 'active'" tone="primary">{{ $t('trips.rate') }}</SwChip>
          </template>
        </ListRow>
      </template>
    </SwCard>

    <p class="section-label">{{ $t('trips.privacy') }}</p>
    <SwCard>
      <ListRow
        :icon="Clock"
        tone="muted"
        :title="$t('trips.autoDelete')"
        :subtitle="$t('trips.autoDeleteSub', { n: session.prefs?.auto_delete_days ?? 30 })"
      />
      <SwButton variant="danger-outline" :icon="Trash2" @click="deleteAll">{{ $t('trips.deleteAll') }}</SwButton>
    </SwCard>
  </main>
</template>
