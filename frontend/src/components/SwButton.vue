<script setup lang="ts">
import type { Component } from 'vue'

withDefaults(
  defineProps<{
    variant?: 'primary' | 'secondary' | 'ghost' | 'danger' | 'danger-outline' | 'success'
    size?: 'md' | 'sm'
    icon?: Component
    block?: boolean
    type?: 'button' | 'submit'
    disabled?: boolean
    loading?: boolean
  }>(),
  { variant: 'primary', size: 'md', block: true, type: 'button' },
)
</script>

<template>
  <button
    :type="type"
    class="sw-btn"
    :class="[`sw-btn--${variant}`, `sw-btn--${size}`, { 'sw-btn--block': block }]"
    :disabled="disabled || loading"
    :aria-busy="loading || undefined"
  >
    <component :is="icon" v-if="icon" :size="size === 'sm' ? 16 : 20" aria-hidden="true" />
    <span><slot /></span>
  </button>
</template>

<style scoped>
.sw-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  min-height: 54px;
  padding: 0 20px;
  border-radius: var(--radius-btn);
  border: 0;
  font-size: 15px;
  font-weight: 700;
  transition: filter 0.15s ease, transform 0.1s ease;
}
.sw-btn:active:not(:disabled) { transform: scale(0.98); }
.sw-btn:hover:not(:disabled) { filter: brightness(1.06); }
.sw-btn:disabled { opacity: 0.5; cursor: default; }
.sw-btn--block { width: 100%; }
.sw-btn--sm { min-height: 40px; padding: 0 14px; font-size: 14px; border-radius: 14px; }

.sw-btn--primary { background: var(--primary); color: var(--on-primary); }
.sw-btn--success { background: var(--success); color: var(--on-primary); }
[data-theme='light'] .sw-btn--success { color: #fff; }
.sw-btn--danger { background: var(--danger); color: #fff; }
[data-theme='dark'] .sw-btn--danger { color: #1a0f1e; }
/* Flat tinted buttons instead of outlines */
.sw-btn--secondary { background: color-mix(in srgb, var(--primary) 14%, var(--surface)); color: var(--primary-text); }
.sw-btn--ghost { background: transparent; color: var(--primary-text); }
.sw-btn--danger-outline { background: color-mix(in srgb, var(--danger) 14%, var(--surface)); color: var(--danger-text); }
</style>
