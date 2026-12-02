<script setup lang="ts">
// SOS: hold 2 s to alert all SOS contacts with the live location; then status + "I'm safe".
import { onBeforeUnmount, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { MapPin, Phone } from 'lucide-vue-next'
import { api, type AlertDetail } from '@/api'
import AlertStatus from '@/components/AlertStatus.vue'
import ListRow from '@/components/ListRow.vue'
import PageHeader from '@/components/PageHeader.vue'
import SwButton from '@/components/SwButton.vue'
import SwCard from '@/components/SwCard.vue'
import { currentPosition } from '@/composables/geolocation'
import { usePolling } from '@/composables/polling'
import { useToastStore } from '@/stores/toast'

const HOLD_MS = 2000
const { t } = useI18n()
const toast = useToastStore()

const alert = ref<AlertDetail | null>(null)
const loaded = ref(false)
const holding = ref(false)
const sending = ref(false)
const hint = ref('')
const located = ref(true)
const busy = ref(false)
let holdTimer: ReturnType<typeof setTimeout> | undefined

usePolling(async () => {
  alert.value = await api.myAlert()
  loaded.value = true
}, 4000)

function startHold() {
  if (sending.value) return
  hint.value = ''
  holding.value = true
  holdTimer = setTimeout(send, HOLD_MS)
}

function cancelHold() {
  if (!holding.value) return
  clearTimeout(holdTimer)
  holding.value = false
  if (!sending.value) hint.value = t('sos.released')
}

async function send() {
  holding.value = false
  sending.value = true
  try {
    const fix = await currentPosition(3000)
    located.value = !!fix
    // Without a fix the server uses the last location of an active trip, if any.
    alert.value = await api.sos({ lat: fix?.point[0] ?? null, lng: fix?.point[1] ?? null })
    if (navigator.vibrate) navigator.vibrate([200, 100, 200])
  } finally {
    sending.value = false
  }
}

async function call999() {
  if (alert.value) alert.value = await api.sos({ call_999: true }).catch(() => alert.value)
  window.location.href = 'tel:999'
}

async function cancelAlert() {
  if (!alert.value || !window.confirm(t('alert.cancelConfirm'))) return
  busy.value = true
  try {
    await api.resolveAlert(alert.value.id)
    alert.value = null
    toast.show(t('alert.cancelled'))
  } finally {
    busy.value = false
  }
}

onBeforeUnmount(() => clearTimeout(holdTimer))
</script>

<template>
  <main class="page sos-page">
    <PageHeader :title="$t('sos.title')" back="/home" />

    <template v-if="loaded && !alert">
      <div class="hold-wrap">
        <button
          type="button"
          class="hold"
          :class="{ 'hold--active': holding }"
          :aria-label="$t('sos.hold')"
          :disabled="sending"
          @pointerdown.prevent="startHold"
          @pointerup="cancelHold"
          @pointerleave="cancelHold"
          @pointercancel="cancelHold"
          @keydown.enter.prevent="startHold"
          @keydown.space.prevent="startHold"
          @keyup.enter="cancelHold"
          @keyup.space="cancelHold"
          @contextmenu.prevent
        >
          <svg class="hold__ring" viewBox="0 0 220 220" aria-hidden="true">
            <circle cx="110" cy="110" r="102" class="hold__track" />
            <circle cx="110" cy="110" r="102" class="hold__bar" />
          </svg>
          <span class="hold__label">SOS</span>
          <span class="hold__sub">{{ sending ? $t('sos.sending') : $t('sos.hold') }}</span>
        </button>
      </div>
      <p class="center text-muted">{{ hint || $t('sos.holdHint') }}</p>
    </template>

    <template v-if="alert">
      <SwCard tone="danger" class="active">
        <span class="pulse" aria-hidden="true">SOS</span>
        <h2 class="title-lg">{{ $t('sos.active') }}</h2>
        <p class="text-sm center">{{ located || alert.lat != null ? $t('sos.location') : $t('sos.noLocation') }}</p>
      </SwCard>

      <SwButton variant="danger" :icon="Phone" @click="call999">{{ $t('sos.call999') }}</SwButton>
      <p class="text-xs text-faint center">{{ $t('sos.call999Hint') }}</p>

      <SwCard v-if="alert.lat != null">
        <ListRow :icon="MapPin" tone="info" :title="$t('watch.lastSeen')" :subtitle="`${alert.lat.toFixed(5)}, ${alert.lng?.toFixed(5)}`" />
      </SwCard>

      <AlertStatus :alert="alert" :busy="busy" @cancel="cancelAlert" />
    </template>
  </main>
</template>

<style scoped>
.hold-wrap { display: grid; place-items: center; padding: 24px 0 8px; }
.hold {
  position: relative;
  width: 220px;
  height: 220px;
  border-radius: 50%;
  border: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 6px;
  background: var(--danger);
  color: #fff;
  touch-action: none;
  user-select: none;
  -webkit-user-select: none;
  transition: transform 0.2s ease;
}
.hold--active { transform: scale(0.96); }
.hold__ring { position: absolute; inset: -8px; width: calc(100% + 16px); height: calc(100% + 16px); transform: rotate(-90deg); }
.hold__track { fill: none; stroke: color-mix(in srgb, var(--danger) 25%, transparent); stroke-width: 8; }
.hold__bar {
  fill: none;
  stroke: #fff;
  stroke-width: 8;
  stroke-linecap: round;
  stroke-dasharray: 641;
  stroke-dashoffset: 641;
}
.hold--active .hold__bar { stroke-dashoffset: 0; transition: stroke-dashoffset 2s linear; }
.hold__label { font-size: 48px; font-weight: 800; letter-spacing: 0.08em; }
.hold__sub { font-size: 14px; font-weight: 600; opacity: 0.9; }
.active { align-items: center; }
.pulse {
  width: 72px;
  height: 72px;
  border-radius: 50%;
  display: grid;
  place-items: center;
  background: var(--danger);
  color: #fff;
  font-weight: 800;
  animation: ping 1.4s ease-out infinite;
}
@keyframes ping {
  0% { box-shadow: 0 0 0 0 color-mix(in srgb, var(--danger) 60%, transparent); }
  100% { box-shadow: 0 0 0 22px transparent; }
}
@media (prefers-reduced-motion: reduce) {
  .pulse { animation: none; }
  .hold--active .hold__bar { transition: none; }
}
</style>
