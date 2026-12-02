<script setup lang="ts">
// Tap the weather card on Home → centred pop-up window (close with ×): now, next 12 hours, next 3 days.
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { AlertTriangle, Sunrise, Sunset, X } from 'lucide-vue-next'
import { api, type Forecast } from '@/api'
import SwChip from './SwChip.vue'
import WeatherIcon from './WeatherIcon.vue'
import { useFormat } from '@/composables/format'
import { vDragScroll } from '@/composables/dragScroll'

const open = defineModel<boolean>('open', { required: true })
const { t, locale } = useI18n()
const fmt = useFormat()

const data = ref<Forecast | null>(null)
const failed = ref(false)

const closeBtn = ref<HTMLButtonElement | null>(null)

function onKey(e: KeyboardEvent) {
  if (e.key === 'Escape') open.value = false
}

watch(open, async (isOpen) => {
  if (!isOpen) {
    window.removeEventListener('keydown', onKey)
    return
  }
  window.addEventListener('keydown', onKey)
  await nextTick()
  closeBtn.value?.focus()
  failed.value = false
  try {
    data.value = await api.forecast()
  } catch {
    failed.value = true
  }
})

const kindLabel = (k: string) => t(`home.weatherKinds.${k}`)

function dayLabel(date: string, i: number) {
  if (i === 0) return t('weather.today')
  if (i === 1) return t('weather.tomorrow')
  return new Date(`${date}T12:00:00Z`).toLocaleDateString(locale.value === 'zh' ? 'zh-CN' : 'en-GB', { weekday: 'short' })
}

onBeforeUnmount(() => window.removeEventListener('keydown', onKey))

// Temperature bars for the 3-day list share one scale.
const range = computed(() => {
  const d = data.value?.daily ?? []
  const lo = Math.min(...d.map((x) => x.min), 0)
  const hi = Math.max(...d.map((x) => x.max), 1)
  return { lo, span: Math.max(hi - lo, 1) }
})
</script>

<template>
  <Teleport defer to="#overlay-root">
  <Transition name="panel">
  <div v-if="open" class="backdrop">
  <section class="panel" role="dialog" aria-modal="true" :aria-label="$t('weather.title')">
    <header class="panel__head">
      <h2 class="title-lg">{{ $t('weather.title') }}</h2>
      <button ref="closeBtn" type="button" class="panel__close" :aria-label="$t('common.close')" @click="open = false">
        <X :size="22" aria-hidden="true" />
      </button>
    </header>
    <div class="panel__body">

    <p v-if="!data && !failed" class="text-muted">{{ $t('weather.loading') }}</p>
    <p v-else-if="failed && !data" class="text-muted">{{ $t('route.failed') }}</p>

    <template v-if="data">
      <!-- Now -->
      <div class="now">
        <WeatherIcon :kind="data.current.kind" :day="data.current.is_day" :size="56" />
        <div class="stack now__text">
          <span class="now__temp">{{ data.current.temp }}°</span>
          <span class="title-md">{{ kindLabel(data.current.kind) }}</span>
          <span class="text-xs text-muted">{{ $t('weather.feelsLike', { n: data.current.feels_like }) }} · {{ $t('weather.wind', { n: data.current.wind }) }}</span>
        </div>
      </div>

      <div v-if="data.warning" class="warn" role="note">
        <AlertTriangle :size="18" aria-hidden="true" />
        <span>
          <strong>{{ $t('weather.warnFrom', { kind: kindLabel(data.warning.kind), time: fmt.time(data.warning.from) }) }}</strong>
          <br />{{ $t('weather.walkTip') }}
        </span>
      </div>
      <p v-else class="text-sm ok">{{ $t('weather.allClear') }}</p>

      <!-- Next 12 hours -->
      <p class="section-label">{{ $t('weather.next12') }}</p>
      <div v-drag-scroll class="hours" role="list">
        <div v-for="(h, i) in data.hourly" :key="h.time" class="hour" role="listitem">
          <span class="text-xs text-muted">{{ i === 0 ? $t('weather.now') : fmt.time(h.time) }}</span>
          <WeatherIcon :kind="h.kind" :day="h.is_day" :size="24" />
          <strong>{{ h.temp }}°</strong>
          <span class="hour__rain" :class="{ 'hour__rain--high': h.precip_prob >= 50 }" :aria-label="$t('weather.rainChance', { n: h.precip_prob })">
            {{ h.precip_prob }}%
          </span>
        </div>
      </div>

      <!-- Next 3 days -->
      <p class="section-label">{{ $t('weather.days') }}</p>
      <div class="days">
        <div v-for="(d, i) in data.daily" :key="d.date" class="day">
          <span class="day__name">{{ dayLabel(d.date, i) }}</span>
          <WeatherIcon :kind="d.kind" :size="22" />
          <span class="day__rain text-xs" :aria-label="$t('weather.rainChance', { n: d.precip_prob })">{{ d.precip_prob }}%</span>
          <span class="day__min text-sm text-muted">{{ d.min }}°</span>
          <span class="day__bar" aria-hidden="true">
            <span
              class="day__fill"
              :style="{ left: `${((d.min - range.lo) / range.span) * 100}%`, width: `${((d.max - d.min) / range.span) * 100}%` }"
            />
          </span>
          <span class="day__max text-sm">{{ d.max }}°</span>
        </div>
      </div>

      <div v-if="data.daily[0]" class="sun">
        <span class="row"><Sunrise :size="18" aria-hidden="true" />{{ $t('weather.sunrise') }} {{ fmt.time(data.daily[0].sunrise) }}</span>
        <span class="row"><Sunset :size="18" aria-hidden="true" />{{ $t('weather.sunset') }} {{ fmt.time(data.daily[0].sunset) }}</span>
      </div>

      <p class="text-xs text-faint center">
        <SwChip v-if="data.demo" tone="muted">{{ $t('common.demoData') }}</SwChip>
        {{ data.demo ? $t('weather.demo') : $t('weather.source') }}
      </p>
    </template>
    </div>
  </section>
  </div>
  </Transition>
  </Teleport>
</template>

<style scoped>
.backdrop {
  position: absolute;
  inset: 0;
  z-index: 45; /* above the tab bar and SOS button, below alert banner/toast */
  display: grid;
  place-items: center;
  padding: 20px 16px;
  background: var(--overlay);
}
.panel {
  width: 100%;
  max-height: 80%;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  border-radius: 28px;
  background: var(--surface);
}
.panel__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 14px 14px 10px 20px;
}
.panel__close {
  flex: none;
  width: 40px;
  height: 40px;
  border-radius: 50%;
  border: 0;
  display: grid;
  place-items: center;
  background: var(--surface-2);
  color: var(--text);
}
.panel__body {
  overflow-y: auto;
  overscroll-behavior: contain;
  padding: 16px 20px 20px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.panel-enter-active, .panel-leave-active { transition: opacity 0.2s ease; }
.panel-enter-active .panel, .panel-leave-active .panel { transition: transform 0.2s ease; }
.panel-enter-from, .panel-leave-to { opacity: 0; }
.panel-enter-from .panel, .panel-leave-to .panel { transform: scale(0.94); }
@media (prefers-reduced-motion: reduce) {
  .panel-enter-active, .panel-leave-active, .panel-enter-active .panel, .panel-leave-active .panel { transition: none; }
}
.now { display: flex; align-items: center; gap: 16px; }
.now__text { gap: 2px; }
.now__temp { font-size: 36px; font-weight: 700; line-height: 1; letter-spacing: -0.02em; }
.warn {
  display: flex;
  gap: 10px;
  align-items: flex-start;
  padding: 12px 14px;
  border-radius: 14px;
  background: color-mix(in srgb, var(--warn-text) 14%, transparent);
  color: var(--text);
  font-size: 14px;
  line-height: 1.4;
}
.warn svg { flex: none; margin-top: 2px; color: var(--warn-text); }
.ok { color: var(--success-text); font-weight: 600; }
.hours { display: flex; gap: 8px; overflow-x: auto; padding: 2px 0; scroll-snap-type: x proximity; overscroll-behavior-x: contain; }
.hour {
  flex: none;
  width: 54px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  padding: 10px 4px;
  border-radius: 14px;
  background: var(--surface-2);
  scroll-snap-align: start;
}
/* Drawn inside the tile so the scrolling row can't clip it. */
.hour:first-child { box-shadow: inset 0 0 0 2px var(--primary-text); background: color-mix(in srgb, var(--primary) 10%, var(--surface-2)); }
.hour__rain { font-size: 11px; color: var(--text-faint); }
.hour__rain--high { color: var(--info-text); font-weight: 700; }
.days { display: flex; flex-direction: column; gap: 10px; }
.day { display: grid; grid-template-columns: 62px 24px 36px 28px 1fr 28px; align-items: center; gap: 6px; }
.day__name { font-weight: 600; font-size: 14px; }
.day__rain { color: var(--info-text); }
.day__min { text-align: right; }
.day__bar { position: relative; height: 6px; border-radius: 3px; background: var(--surface-2); }
.day__fill { position: absolute; top: 0; bottom: 0; border-radius: 3px; background: var(--warn); }
.sun { display: flex; justify-content: space-around; font-size: 14px; color: var(--text-muted); }
.sun .row { gap: 6px; }
</style>
