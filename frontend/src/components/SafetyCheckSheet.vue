<script setup lang="ts">
// "Are you OK?" — answered by the walker before the deadline, or contacts get alerted.
import { computed } from 'vue'
import { AlertTriangle, Bus, CheckCircle2, ShieldAlert } from 'lucide-vue-next'
import type { SafetyCheck } from '@/api'
import BottomSheet from './BottomSheet.vue'
import IconBadge from './IconBadge.vue'
import SwButton from './SwButton.vue'
import { useSecondsLeft } from '@/composables/polling'

const props = defineProps<{ check: SafetyCheck | null; busy?: boolean }>()
const emit = defineEmits<{ respond: [response: 'ok' | 'changed_transport' | 'help'] }>()

const open = computed({
  get: () => !!props.check && props.check.response === null,
  set: () => {
    /* can't be dismissed without answering */
  },
})
const left = useSecondsLeft(() => props.check?.deadline)
const total = computed(() =>
  props.check ? Math.max(1, (new Date(props.check.deadline).getTime() - new Date(props.check.created_at).getTime()) / 1000) : 60,
)
const ring = computed(() => 2 * Math.PI * 34 * (left.value / total.value))
</script>

<template>
  <BottomSheet v-model:open="open" :label="$t('check.title')">
    <div class="head">
      <IconBadge :icon="AlertTriangle" tone="warn" :size="56" round />
      <h2 class="title-lg">{{ $t('check.title') }}</h2>
      <p class="text-muted center">{{ check ? $t(`check.reasons.${check.trigger}`) : '' }}</p>
    </div>
    <div class="timer" role="timer" :aria-label="$t('check.countdown', { s: left })">
      <svg viewBox="0 0 80 80" aria-hidden="true">
        <circle cx="40" cy="40" r="34" class="timer__track" />
        <circle cx="40" cy="40" r="34" class="timer__bar" :stroke-dasharray="`${ring} 999`" />
      </svg>
      <span class="timer__num">{{ left }}</span>
    </div>
    <p class="text-sm text-muted center">{{ $t('check.countdown', { s: left }) }}</p>
    <SwButton variant="success" :icon="CheckCircle2" :disabled="busy" @click="emit('respond', 'ok')">{{ $t('check.ok') }}</SwButton>
    <SwButton variant="secondary" :icon="Bus" :disabled="busy" @click="emit('respond', 'changed_transport')">{{ $t('check.transport') }}</SwButton>
    <SwButton variant="danger" :icon="ShieldAlert" :disabled="busy" @click="emit('respond', 'help')">{{ $t('check.help') }}</SwButton>
  </BottomSheet>
</template>

<style scoped>
.head { display: flex; flex-direction: column; align-items: center; gap: 8px; }
.timer { position: relative; width: 96px; height: 96px; align-self: center; }
.timer svg { width: 100%; height: 100%; transform: rotate(-90deg); }
.timer__track { fill: none; stroke: var(--surface-2); stroke-width: 7; }
.timer__bar { fill: none; stroke: var(--warn-text); stroke-width: 7; stroke-linecap: round; transition: stroke-dasharray 0.5s linear; }
.timer__num { position: absolute; inset: 0; display: grid; place-items: center; font-size: 28px; font-weight: 700; }
</style>
