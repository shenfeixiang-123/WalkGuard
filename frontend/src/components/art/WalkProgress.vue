<script setup lang="ts">
// Progress track for a walk home: the little walker moves along it toward the coral home pin.
import { computed } from 'vue'
import { walkerSvg } from './walker'

const props = defineProps<{ fraction: number; label: string; alert?: boolean }>()
const pct = computed(() => Math.min(100, Math.max(0, props.fraction * 100)))
const figure = walkerSvg(34) // static markup from our own illustration kit
</script>

<template>
  <div
    class="walk"
    :class="{ 'walk--alert': alert }"
    role="progressbar"
    :aria-label="label"
    aria-valuemin="0"
    aria-valuemax="100"
    :aria-valuenow="Math.round(pct)"
  >
    <span class="walk__track"><span class="walk__fill" :style="{ width: `${pct}%` }" /></span>
    <span class="walk__walker" :style="{ left: `${pct}%` }" aria-hidden="true" v-html="figure" />
    <svg class="walk__home" width="28" height="34" viewBox="-15 -38 30 42" aria-hidden="true">
      <path d="M0 4 C0 4 15 -9 15 -20 A15 15 0 0 0 -15 -20 C-15 -9 0 4 0 4 Z" fill="#F2795B" />
      <path d="M-7 -21 L0 -27 L7 -21 V-14 H-7 Z" fill="#FFFFFF" />
    </svg>
  </div>
</template>

<style scoped>
.walk { position: relative; height: 46px; margin: 0 22px 0 8px; }
.walk__track {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 4px;
  height: 10px;
  border-radius: 5px;
  background: var(--surface-2);
  overflow: hidden;
}
.walk__fill { display: block; height: 100%; border-radius: 5px; background: var(--primary); transition: width 0.6s ease; }
.walk--alert .walk__fill { background: var(--danger); }
.walk__walker {
  position: absolute;
  bottom: 9px;
  transform: translateX(-50%);
  transition: left 0.6s ease;
  line-height: 0;
}
.walk__walker :deep(svg) { display: block; overflow: visible; }
.walk__home { position: absolute; right: -20px; bottom: 6px; }
@media (prefers-reduced-motion: reduce) {
  .walk__fill, .walk__walker { transition: none; }
}
</style>
