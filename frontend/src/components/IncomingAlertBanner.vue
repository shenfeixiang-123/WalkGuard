<script setup lang="ts">
// For trusted contacts: a red banner on every page while someone they look after needs help.
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { BatteryLow, ShieldAlert, X } from 'lucide-vue-next'
import { api, type AlertDetail, type BatteryNotice } from '@/api'
import { useI18n } from 'vue-i18n'
import { useSessionStore } from '@/stores/session'

const session = useSessionStore()
const { t } = useI18n()
const route = useRoute()
const alerts = ref<AlertDetail[]>([])
const notices = ref<BatteryNotice[]>([])
const dismissed = ref<string[]>([])
let timer: ReturnType<typeof setInterval> | undefined

async function poll() {
  if (!session.user) {
    alerts.value = []
    return
  }
  try {
    const [a, n] = await Promise.all([api.incomingAlerts(), api.batteryNotices().catch(() => [] as BatteryNotice[])])
    alerts.value = a
    notices.value = n
  } catch {
    /* keep the last known state */
  }
}

watch(
  () => session.user?.id,
  (id) => {
    clearInterval(timer)
    alerts.value = []
    notices.value = []
    if (id) {
      poll()
      timer = setInterval(poll, 6000)
    }
  },
  { immediate: true },
)

// Hide the banner on that person's own watch page.
const shown = computed(() => alerts.value.find((a) => route.path !== `/watch/${a.user_id}`) ?? null)
// Amber, dismissible notice for a friend's low battery (only when there's no red alert to show).
const noticeKey = (n: BatteryNotice) => `${n.trip_id}`
const notice = computed(() =>
  shown.value ? null : notices.value.find((n) => route.path !== `/watch/${n.user_id}` && !dismissed.value.includes(noticeKey(n))) ?? null,
)
const alertText = (a: AlertDetail) =>
  a.kind === 'sos'
    ? t('alert.banner', { name: a.person?.name ?? '' })
    : a.kind === 'lost_contact'
      ? t('lost.banner', { name: a.person?.name ?? '' })
      : t('alert.bannerNoResponse', { name: a.person?.name ?? '' })
</script>

<template>
  <RouterLink v-if="shown" :to="`/watch/${shown.user_id}`" class="banner" role="alert">
    <ShieldAlert :size="20" aria-hidden="true" />
    <span class="banner__text">{{ alertText(shown) }}</span>
    <span class="banner__open">{{ $t('alert.open') }}</span>
  </RouterLink>
  <div v-else-if="notice" class="banner banner--notice" role="status">
    <BatteryLow :size="20" aria-hidden="true" />
    <RouterLink :to="`/watch/${notice.user_id}`" class="banner__text">
      {{ $t('battery.banner', { name: notice.person?.name ?? '', n: Math.round((notice.battery_level ?? 0) * 100) }) }}
    </RouterLink>
    <button type="button" class="banner__close" :aria-label="$t('common.close')" @click="dismissed.push(noticeKey(notice))">
      <X :size="18" aria-hidden="true" />
    </button>
  </div>
</template>

<style scoped>
.banner {
  position: absolute;
  top: 10px;
  left: 12px;
  right: 12px;
  z-index: 40;
  display: flex;
  align-items: center;
  gap: 10px;
  min-height: 52px;
  padding: 10px 14px;
  border-radius: 20px;
  background: var(--danger);
  color: #fff;
  font-weight: 600;
  animation: pulse 1.6s ease-in-out infinite;
}
.banner__text { flex: 1; font-size: 14px; line-height: 1.3; }
.banner__open { font-size: 13px; text-decoration: underline; }
@keyframes pulse {
  50% { filter: brightness(1.12); }
}
@media (prefers-reduced-motion: reduce) {
  .banner { animation: none; }
}
.banner--notice { background: #f5c451; color: #3a2a00; animation: none; }
.banner--notice .banner__text { color: inherit; }
.banner__close { flex: none; width: 32px; height: 32px; border: 0; border-radius: 50%; display: grid; place-items: center; background: transparent; color: inherit; }
</style>
