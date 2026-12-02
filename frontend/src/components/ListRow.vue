<script setup lang="ts">
import { computed, type Component } from 'vue'
import { RouterLink } from 'vue-router'
import { ChevronRight } from 'lucide-vue-next'
import IconBadge from './IconBadge.vue'

const props = defineProps<{
  title: string
  subtitle?: string
  icon?: Component
  tone?: 'primary' | 'info' | 'success' | 'warn' | 'danger' | 'muted'
  to?: string
  chevron?: boolean
  dim?: boolean
}>()

const tag = computed(() => (props.to ? RouterLink : 'div'))
</script>

<template>
  <component :is="tag" :to="to" class="list-row" :class="{ 'list-row--link': to, 'list-row--dim': dim }">
    <slot name="lead">
      <IconBadge v-if="icon" :icon="icon" :tone="tone ?? 'primary'" :size="36" />
    </slot>
    <span class="list-row__text">
      <span class="list-row__title">{{ title }}</span>
      <span v-if="subtitle" class="list-row__sub">{{ subtitle }}</span>
      <slot name="extra" />
    </span>
    <slot name="right">
      <ChevronRight v-if="chevron || to" class="list-row__chev" :size="18" aria-hidden="true" />
    </slot>
  </component>
</template>

<style scoped>
.list-row {
  display: flex;
  align-items: center;
  gap: 12px;
  min-height: var(--tap);
}
.list-row--link { border-radius: 12px; }
.list-row--link:hover .list-row__title { color: var(--primary-text); }
.list-row__text { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.list-row__title { font-size: 15px; font-weight: 700; }
.list-row__sub { font-size: 13px; color: var(--text-muted); line-height: 1.35; }
.list-row--dim .list-row__title { color: var(--text-muted); }
.list-row--dim .list-row__sub { color: var(--text-faint); }
.list-row__chev { color: var(--text-faint); flex: none; }
</style>
