<script setup lang="ts">
// Safety points along a route, in walking order: 24-hour shops, police, A&E, campus security.
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ChevronDown, Hospital, Phone, ShieldCheck, Siren, Store } from 'lucide-vue-next'
import type { SafetyPoint } from '@/api'

const props = withDefaults(defineProps<{ points: SafetyPoint[]; max?: number }>(), { max: 3 })
const { t } = useI18n()
const expanded = ref(false)

const ICONS = { open24: Store, police: Siren, hospital: Hospital, security: ShieldCheck } as const
const shown = computed(() => (expanded.value ? props.points : props.points.slice(0, props.max)))

function where(p: SafetyPoint) {
  const along = p.along_m >= 1000 ? t('places.alongKm', { n: (p.along_m / 1000).toFixed(1) }) : t('places.alongM', { n: Math.max(10, Math.round(p.along_m / 10) * 10) })
  // The type name already says "24 hours" for shops and campus security — don't repeat it.
  const parts = [p.open_24h && p.type !== 'open24' && p.type !== 'security' ? t('places.open24') : '', along]
  if (p.off_m > 15 && p.on_map !== false) parts.push(t('places.off', { n: Math.round(p.off_m / 5) * 5 }))
  return parts.filter(Boolean).join(' · ')
}
</script>

<template>
  <ul class="pts">
    <li v-for="p in shown" :key="p.id" class="pt">
      <span class="pt__icon" :class="`pt__icon--${p.type}`" aria-hidden="true">
        <component :is="ICONS[p.type]" :size="17" :stroke-width="2.4" />
      </span>
      <span class="pt__text">
        <span class="pt__name">{{ p.name || $t(`places.types.${p.type}`) }}</span>
        <span class="pt__sub">{{ p.name ? `${$t(`places.types.${p.type}`)} · ` : '' }}{{ where(p) }}</span>
        <a v-if="p.phone" class="pt__call" :href="`tel:${p.phone}`" :aria-label="`${$t('places.call')} ${p.phone_label}`">
          <Phone :size="13" :stroke-width="2.4" aria-hidden="true" />{{ p.phone_label }}
        </a>
      </span>
    </li>
  </ul>
  <button v-if="points.length > max" type="button" class="more" :aria-expanded="expanded" @click="expanded = !expanded">
    {{ expanded ? $t('places.less') : $t('places.more', { n: points.length - max }) }}
    <ChevronDown :size="15" :stroke-width="2.6" class="more__chev" :class="{ 'more__chev--up': expanded }" aria-hidden="true" />
  </button>
</template>

<style scoped>
.pts { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 10px; }
.pt { display: flex; align-items: flex-start; gap: 12px; }
.pt__icon { margin-top: 2px; }
.pt__icon {
  flex: none;
  width: 34px;
  height: 34px;
  border-radius: 50%;
  display: grid;
  place-items: center;
  color: #fff;
}
.pt__icon--open24 { background: #1e9e90; }
.pt__icon--police { background: #3442b8; }
.pt__icon--hospital { background: #d63c2e; }
.pt__icon--security { background: #7c66d9; }
.pt__text { flex: 1; min-width: 0; display: flex; flex-direction: column; line-height: 1.3; }
.pt__name { font-size: 14px; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.pt__sub { font-size: 12px; color: var(--text-muted); }
.pt__call {
  align-self: flex-start;
  margin-top: 6px;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 5px 10px;
  border-radius: var(--radius-pill);
  background: color-mix(in srgb, var(--lilac) 16%, var(--surface));
  color: var(--lilac-text);
  font-size: 12px;
  font-weight: 800;
  white-space: nowrap;
}
.more {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  width: 100%;
  margin-top: 2px;
  padding: 10px 0 0;
  border: 0;
  border-top: 1px solid var(--border);
  border-radius: 0;
  background: none;
  color: var(--primary-text);
  font-size: 13px;
  font-weight: 800;
}
.more:focus-visible { outline: 2px solid var(--primary-text); outline-offset: 2px; border-radius: 6px; }
.more__chev { transition: transform 0.2s ease; }
.more__chev--up { transform: rotate(180deg); }
</style>
