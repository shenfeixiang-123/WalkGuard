<script setup lang="ts">
import type { Component } from 'vue'

withDefaults(
  defineProps<{
    icon: Component
    tone?: 'primary' | 'info' | 'success' | 'warn' | 'danger' | 'muted'
    size?: number
    round?: boolean
    solid?: boolean
  }>(),
  { tone: 'primary', size: 40 },
)
</script>

<template>
  <span
    class="badge"
    :class="[`tone-${tone}`, { 'badge--round': round, 'badge--solid': solid, soft: !solid }]"
    :style="{ width: `${size}px`, height: `${size}px` }"
    aria-hidden="true"
  >
    <component :is="icon" :size="Math.round(size * 0.5)" />
  </span>
</template>

<style scoped>
.badge {
  flex: none;
  display: inline-grid;
  place-items: center;
  border-radius: 32%;
}
.badge--round { border-radius: 50%; }
.badge--solid { background: var(--tone); color: var(--surface); }
</style>
