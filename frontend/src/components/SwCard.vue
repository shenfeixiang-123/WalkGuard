<script setup lang="ts">
defineProps<{ flush?: boolean; tone?: 'success' | 'warn' | 'danger' | 'info' }>()
</script>

<template>
  <div class="sw-card" :class="[{ 'sw-card--flush': flush }, tone ? `sw-card--${tone} tone-${tone}` : '']">
    <slot />
  </div>
</template>

<style scoped>
.sw-card {
  background: var(--surface);
  border-radius: var(--radius-card);
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.sw-card--flush { padding: 0; gap: 0; overflow: hidden; }
/* Tinted cards: a flat colour block instead of a border */
.sw-card--success, .sw-card--warn, .sw-card--danger, .sw-card--info {
  background: color-mix(in srgb, var(--tone) 16%, var(--surface));
}
</style>
