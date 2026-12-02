<script setup lang="ts">
// Floating SOS — only shown while Companion Mode is on (see App.vue).
withDefaults(defineProps<{ aboveTabs?: boolean }>(), { aboveTabs: true })
</script>

<template>
  <RouterLink to="/sos" class="sos-fab" :class="{ 'sos-fab--low': !aboveTabs }" :aria-label="$t('sos.title')">
    <span class="sos-fab__ring" aria-hidden="true" />
    SOS
  </RouterLink>
</template>

<style scoped>
.sos-fab {
  position: absolute;
  right: 18px;
  bottom: calc(var(--tabbar-h) + 14px);
  z-index: 20;
  width: 72px;
  height: 72px;
  border-radius: 50%;
  display: grid;
  place-items: center;
  background: var(--danger);
  color: #fff;
  font-size: 17px;
  font-weight: 800;
  letter-spacing: 0.08em;
  border: 5px solid color-mix(in srgb, var(--danger) 22%, var(--bg));
}
[data-theme='dark'] .sos-fab { color: #1a0f1e; }
/* Pages without the tab bar (Companion Mode): sit in the thumb zone at the bottom right. */
.sos-fab--low { bottom: calc(24px + env(safe-area-inset-bottom)); }
.sos-fab__ring {
  position: absolute;
  inset: -5px;
  border-radius: 50%;
  animation: sos-ping 2.4s ease-out infinite;
}
@keyframes sos-ping {
  0% { box-shadow: 0 0 0 0 color-mix(in srgb, var(--danger) 45%, transparent); }
  70%, 100% { box-shadow: 0 0 0 14px transparent; }
}
@media (prefers-reduced-motion: reduce) {
  .sos-fab__ring { animation: none; }
}
</style>
