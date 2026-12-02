<script setup lang="ts">
// The walker's own active alert: who was notified, who responded, cancel.
import { computed } from 'vue'
import { Phone, ShieldAlert } from 'lucide-vue-next'
import type { AlertDetail } from '@/api'
import ListRow from './ListRow.vue'
import SwButton from './SwButton.vue'
import SwCard from './SwCard.vue'
import SwChip from './SwChip.vue'
import UserAvatar from './UserAvatar.vue'
import { useFormat } from '@/composables/format'

const props = defineProps<{ alert: AlertDetail; busy?: boolean }>()
const emit = defineEmits<{ cancel: [] }>()
const fmt = useFormat()

const onTheWay = computed(() => props.alert.responses.filter((r) => r.action === 'on_my_way'))
const called = computed(() => props.alert.responses.filter((r) => r.action === 'called'))
</script>

<template>
  <SwCard tone="danger" class="alert-status">
    <div class="row alert-status__head">
      <ShieldAlert :size="22" aria-hidden="true" />
      <strong>{{ alert.kind === 'sos' ? $t('alert.sentSos') : alert.kind === 'lost_contact' ? $t('lost.sent') : $t('alert.sent') }}</strong>
    </div>
    <p v-if="alert.kind === 'no_response'" class="text-sm">{{ $t('alert.noResponse') }}</p>
    <p v-else-if="alert.kind === 'lost_contact'" class="text-sm">{{ $t('lost.sentSub') }}</p>

    <template v-for="r in onTheWay" :key="`w${r.viewer_id}`">
      <ListRow :title="$t('alert.onTheirWay', { name: r.name })" :subtitle="fmt.time(r.created_at)">
        <template #lead><UserAvatar :initial="r.initial" :color="r.avatar_color" :avatar="r.avatar" :size="36" /></template>
      </ListRow>
    </template>
    <template v-for="r in called" :key="`c${r.viewer_id}`">
      <ListRow :icon="Phone" tone="info" :title="$t('alert.called', { name: r.name })" :subtitle="fmt.time(r.created_at)" />
    </template>
    <p v-if="!alert.responses.length" class="text-sm text-muted">{{ $t('sos.waiting') }}</p>

    <hr class="divider" />
    <div v-for="d in alert.deliveries" :key="d.name" class="row row--between">
      <span class="text-sm">{{ d.name }}</span>
      <SwChip :tone="d.in_app ? 'success' : 'muted'">{{ d.in_app ? $t('alert.deliveredApp') : $t('alert.deliveredSms') }}</SwChip>
    </div>

    <SwButton variant="secondary" :disabled="busy" @click="emit('cancel')">{{ $t('alert.cancel') }}</SwButton>
  </SwCard>
</template>

<style scoped>
.alert-status__head { gap: 10px; color: var(--danger-text); }
</style>
