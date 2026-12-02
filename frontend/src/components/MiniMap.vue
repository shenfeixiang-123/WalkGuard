<script setup lang="ts">
// Decorative map preview, drawn in the flat illustration palette.
withDefaults(defineProps<{ height?: number }>(), { height: 140 })
</script>

<template>
  <svg class="mini-map" :style="{ height: `${height}px` }" viewBox="0 0 353 140" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
    <rect width="353" height="140" fill="var(--map-bg)" />
    <rect x="194" y="8" width="134" height="34" rx="14" fill="var(--map-park)" />
    <path d="M-20 126 C 106 104, 212 140, 373 118" stroke="var(--map-water)" stroke-width="30" fill="none" />
    <g stroke="var(--map-minor)" stroke-width="5">
      <line x1="-10" y1="0" x2="10" y2="140" /><line x1="48" y1="0" x2="68" y2="140" />
      <line x1="106" y1="0" x2="126" y2="140" /><line x1="164" y1="0" x2="184" y2="140" />
      <line x1="222" y1="0" x2="242" y2="140" /><line x1="280" y1="0" x2="300" y2="140" />
      <line x1="0" y1="20" x2="353" y2="6" /><line x1="0" y1="72" x2="353" y2="58" />
      <line x1="0" y1="124" x2="353" y2="110" />
    </g>
    <g stroke="var(--map-road)" stroke-width="12">
      <line x1="0" y1="59" x2="353" y2="50" /><line x1="106" y1="0" x2="134" y2="140" />
    </g>
    <path d="M63 105 L126 101 L117 56 L282 52 L282 34" stroke="var(--primary)" stroke-opacity="0.18" stroke-width="15" fill="none" stroke-linejoin="round" stroke-linecap="round" />
    <path d="M63 105 L126 101 L117 56 L282 52 L282 34" stroke="var(--primary)" stroke-width="6" fill="none" stroke-linejoin="round" stroke-linecap="round" />
    <circle cx="63" cy="105" r="9" fill="#fff" stroke="var(--primary)" stroke-width="4" />
    <g transform="translate(282,48)">
      <path d="M0 4 C0 4 15 -9 15 -20 A15 15 0 0 0 -15 -20 C-15 -9 0 4 0 4 Z" fill="#F2795B" />
      <path d="M-7 -21 L0 -27 L7 -21 V-14 H-7 Z" fill="#fff" />
    </g>
  </svg>
</template>

<style scoped>
.mini-map { display: block; width: 100%; }
</style>
