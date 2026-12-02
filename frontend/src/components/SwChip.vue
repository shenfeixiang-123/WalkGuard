<script setup lang="ts">
import type { Component } from 'vue'

withDefaults(
  defineProps<{ tone?: 'primary' | 'info' | 'success' | 'warn' | 'danger' | 'muted'; icon?: Component; solid?: boolean }>(),
  { tone: 'muted' },
)
</script>

<template>
  <span class="chip" :class="[`tone-${tone}`, solid ? 'chip--solid' : 'soft']">
    <component :is="icon" v-if="icon" :size="14" aria-hidden="true" />
    <slot />
  </span>
</template>

<style scoped>
.chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 11px;
  border-radius: var(--radius-pill);
  font-size: 12px;
  font-weight: 700;
  white-space: nowrap;
  flex: none;
}
.chip--solid { background: var(--tone); color: var(--surface); }
[data-theme='light'] .chip--solid { color: #fff; }
</style>
