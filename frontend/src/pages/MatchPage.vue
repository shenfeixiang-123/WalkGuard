<script setup lang="ts">
// One Walk Together match: meeting point, chat, status (meet → walk → home), report.
import { computed, nextTick, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { Flag, Footprints, GraduationCap, Home as HomeIcon, LogOut, MapPin, Send, ShieldCheck } from 'lucide-vue-next'
import { api, type BuddyMatch, type ReportReason } from '@/api'
import BottomSheet from '@/components/BottomSheet.vue'
import ListRow from '@/components/ListRow.vue'
import MapView from '@/components/MapView.vue'
import PageHeader from '@/components/PageHeader.vue'
import SwButton from '@/components/SwButton.vue'
import SwCard from '@/components/SwCard.vue'
import SwChip from '@/components/SwChip.vue'
import UserAvatar from '@/components/UserAvatar.vue'
import { useFormat } from '@/composables/format'
import { usePolling } from '@/composables/polling'
import { useSessionStore } from '@/stores/session'
import { useToastStore } from '@/stores/toast'
import type { LatLng } from '@/utils/geo'

const QUICK = ['at_entrance', 'running_late', 'wearing', 'on_my_way', 'here'] as const
const REASONS: ReportReason[] = ['no_show', 'made_me_uncomfortable', 'inappropriate_messages', 'other']
const STEPS = ['invited', 'meeting', 'walking', 'arrived'] as const

const { t } = useI18n()
const fmt = useFormat()
const route = useRoute()
const router = useRouter()
const session = useSessionStore()
const toast = useToastStore()

const match = ref<BuddyMatch | null>(null)
const missing = ref(false)
const text = ref('')
const sending = ref(false)
const reportOpen = ref(false)
const chatEnd = ref<HTMLElement | null>(null)

const id = computed(() => Number(route.params.id))
const name = computed(() => match.value?.buddy.name ?? '')
const live = computed(() => match.value?.status === 'meeting' || match.value?.status === 'walking')
const stepIndex = computed(() => STEPS.indexOf((match.value?.status ?? 'invited') as (typeof STEPS)[number]))
const meet = computed<LatLng | null>(() => (match.value?.meet_point ? [match.value.meet_point.lat, match.value.meet_point.lng] : null))
const myStart = computed<LatLng | null>(() =>
  match.value?.my_request.from_lat != null && match.value.my_request.from_lng != null
    ? [match.value.my_request.from_lat, match.value.my_request.from_lng]
    : null,
)

usePolling(async () => {
  try {
    match.value = await api.match(id.value)
  } catch {
    missing.value = true
  }
}, 3000)

watch(
  () => match.value?.messages.length,
  async () => {
    await nextTick()
    chatEnd.value?.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
  },
)

async function send(body: string) {
  const msg = body.trim()
  if (!msg || sending.value) return
  sending.value = true
  try {
    match.value = await api.sendMessage(id.value, msg)
    text.value = ''
  } finally {
    sending.value = false
  }
}

async function setStatus(status: 'walking' | 'arrived' | 'left') {
  if (status === 'left' && !window.confirm(t('buddy.leaveConfirm', { name: name.value }))) return
  match.value = await api.setMatchStatus(id.value, status)
}

async function report(reason: ReportReason) {
  match.value = await api.reportBuddy(id.value, reason)
  reportOpen.value = false
  toast.show(t('buddy.reported', { name: name.value }))
}
</script>

<template>
  <main class="page page--tabs">
    <PageHeader :title="match ? $t('buddy.activeWalk', { name }) : $t('buddy.title')" back="/buddy" />

    <SwCard v-if="missing && !match"><p class="text-muted">{{ $t('buddy.ended') }}</p></SwCard>

    <template v-if="match">
      <!-- Who -->
      <SwCard>
        <ListRow :title="match.buddy.name" :subtitle="`${match.buddy_request.from_area} → ${match.buddy_request.to_area}`">
          <template #lead><UserAvatar :initial="match.buddy.initial" :color="match.buddy.avatar_color" :avatar="match.buddy.avatar" :size="48" /></template>
          <template #right>
            <SwChip v-if="match.buddy.uni_verified" tone="success" :icon="GraduationCap">{{ match.buddy.university }}</SwChip>
          </template>
        </ListRow>
        <ol class="steps" :aria-label="$t(`buddy.status.${match.status}`)">
          <li
            v-for="(s, i) in STEPS"
            :key="s"
            class="step"
            :class="{ 'step--done': match.status !== 'left' && i <= stepIndex, 'step--now': i === stepIndex }"
          >
            <span class="step__dot" aria-hidden="true" />
            <span>{{ $t(`buddy.step${s.charAt(0).toUpperCase()}${s.slice(1)}`) }}</span>
          </li>
        </ol>
      </SwCard>

      <!-- Invited, waiting -->
      <SwCard v-if="match.status === 'invited'">
        <p class="text-muted">{{ $t('buddy.waitingAccept', { name }) }}</p>
        <SwButton v-if="match.role === 'inviter'" variant="secondary" @click="setStatus('left')">{{ $t('buddy.withdraw') }}</SwButton>
      </SwCard>

      <!-- Meeting point -->
      <template v-if="live && match.meet_point">
        <SwCard flush>
          <MapView :dest="meet" :origin="myStart" height="190px" :label="$t('buddy.meetAt')" />
        </SwCard>
        <SwCard>
          <ListRow :icon="MapPin" tone="primary" :title="`${$t('buddy.meetAt')}: ${match.meet_point.label}`" :subtitle="match.meet_point.detail" />
          <p class="row tip text-xs text-muted"><ShieldCheck :size="14" aria-hidden="true" />{{ $t('buddy.meetTips') }}</p>
        </SwCard>
      </template>

      <!-- Status actions -->
      <div v-if="live" class="stack actions">
        <SwButton v-if="match.status === 'meeting'" :icon="Footprints" @click="setStatus('walking')">{{ $t('buddy.met') }}</SwButton>
        <template v-if="match.status === 'walking'">
          <SwButton variant="success" :icon="HomeIcon" @click="setStatus('arrived')">{{ $t('buddy.arrived') }}</SwButton>
          <RouterLink to="/route" custom v-slot="{ navigate }">
            <SwButton variant="secondary" :icon="ShieldCheck" @click="navigate">{{ $t('buddy.alsoCompanion') }}</SwButton>
          </RouterLink>
        </template>
      </div>

      <SwCard v-if="match.status === 'arrived'" tone="success"><p class="title-md">{{ $t('buddy.done') }}</p></SwCard>
      <SwCard v-if="match.status === 'left'"><p class="text-muted">{{ $t('buddy.ended') }}</p></SwCard>
      <SwButton v-if="!live && match.status !== 'invited'" variant="secondary" @click="router.push('/buddy')">{{ $t('buddy.back') }}</SwButton>

      <!-- Chat -->
      <template v-if="live || match.messages.length">
        <p class="section-label">{{ $t('buddy.chat') }}</p>
        <SwCard class="chat">
          <p class="text-xs text-faint">{{ $t('buddy.chatHint') }}</p>
          <div class="msgs" aria-live="polite">
            <div
              v-for="m in match.messages"
              :key="m.id"
              class="msg"
              :class="m.sender_id === session.user?.id ? 'msg--me' : 'msg--them'"
            >
              <span class="msg__text">{{ m.text }}</span>
              <span class="msg__time">{{ fmt.time(m.created_at) }}</span>
            </div>
            <span ref="chatEnd" />
          </div>
          <template v-if="live">
            <div class="quick">
              <button v-for="q in QUICK" :key="q" type="button" class="quick__btn" @click="send($t(`buddy.quick.${q}`))">
                {{ $t(`buddy.quick.${q}`) }}
              </button>
            </div>
            <form class="compose" @submit.prevent="send(text)">
              <input v-model="text" class="compose__input" maxlength="300" :placeholder="$t('buddy.placeholder', { name })" :aria-label="$t('buddy.placeholder', { name })" />
              <button type="submit" class="compose__send" :disabled="!text.trim() || sending" :aria-label="$t('buddy.send')">
                <Send :size="18" aria-hidden="true" />
              </button>
            </form>
          </template>
        </SwCard>
      </template>

      <!-- Leave / report -->
      <div class="row footer">
        <SwButton v-if="live" variant="ghost" size="sm" :block="false" :icon="LogOut" @click="setStatus('left')">{{ $t('buddy.leave') }}</SwButton>
        <SwButton v-if="!match.reported" variant="ghost" size="sm" :block="false" :icon="Flag" @click="reportOpen = true">{{ $t('buddy.report', { name }) }}</SwButton>
      </div>
    </template>

    <BottomSheet v-model:open="reportOpen" :label="$t('buddy.reportTitle')">
      <h2 class="title-lg">{{ $t('buddy.reportTitle') }}</h2>
      <SwButton v-for="r in REASONS" :key="r" variant="secondary" @click="report(r)">{{ $t(`buddy.reasons.${r}`) }}</SwButton>
      <SwButton variant="ghost" @click="reportOpen = false">{{ $t('common.cancel') }}</SwButton>
    </BottomSheet>
  </main>
</template>

<style scoped>
.steps { display: flex; justify-content: space-between; list-style: none; padding: 0; margin: 4px 0 0; }
.step { flex: 1; display: flex; flex-direction: column; align-items: center; gap: 6px; font-size: 12px; color: var(--text-faint); position: relative; }
.step:not(:first-child)::before {
  content: '';
  position: absolute;
  top: 6px;
  right: 50%;
  width: 100%;
  height: 2px;
  background: var(--border);
  z-index: 0;
}
.step--done:not(:first-child)::before { background: var(--success-text); }
.step__dot { width: 14px; height: 14px; border-radius: 50%; background: var(--surface-2); border: 2px solid var(--border); z-index: 1; }
.step--done { color: var(--text); }
.step--done .step__dot { background: var(--success-text); border-color: var(--success-text); }
.step--now { font-weight: 700; }
.tip { gap: 8px; align-items: flex-start; }
.tip svg { flex: none; margin-top: 1px; }
.actions { gap: 10px; }
.chat { gap: 10px; }
.msgs { display: flex; flex-direction: column; gap: 6px; max-height: 260px; overflow-y: auto; }
.msg { max-width: 78%; padding: 8px 12px; border-radius: 16px; display: flex; flex-direction: column; gap: 2px; }
.msg--me { align-self: flex-end; background: var(--primary); color: var(--on-primary); border-bottom-right-radius: 6px; }
.msg--them { align-self: flex-start; background: var(--surface-2); border-bottom-left-radius: 6px; }
.msg__text { font-size: 15px; line-height: 1.35; white-space: pre-wrap; overflow-wrap: anywhere; }
.msg__time { font-size: 11px; opacity: 0.7; align-self: flex-end; }
.quick { display: flex; gap: 6px; overflow-x: auto; padding-bottom: 2px; }
.quick__btn {
  flex: none;
  min-height: 34px;
  padding: 0 12px;
  border-radius: var(--radius-pill);
  border: 0;
  background: color-mix(in srgb, var(--primary) 14%, var(--surface));
  color: var(--primary-text);
  font-size: 13px;
  font-weight: 700;
  white-space: nowrap;
}
.compose { display: flex; gap: 8px; }
.compose__input {
  flex: 1;
  min-height: 46px;
  padding: 0 14px;
  border-radius: 23px;
  border: 2px solid var(--border);
  background: var(--surface);
  color: var(--text);
  font-size: 16px;
  outline: none;
}
.compose__input:focus { border-color: var(--primary-text); }
.compose__send { width: 46px; height: 46px; border-radius: 50%; border: 0; display: grid; place-items: center; background: var(--primary); color: var(--on-primary); }
.compose__send:disabled { opacity: 0.5; }
.footer { justify-content: center; gap: 4px; flex-wrap: wrap; }
</style>
