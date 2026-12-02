<script setup lang="ts">
import { useRoute } from 'vue-router'
import { Home, Map, User, Users } from 'lucide-vue-next'

const route = useRoute()
const tabs = [
  { key: 'home', to: '/home', icon: Home, label: 'tabs.home' },
  { key: 'routes', to: '/route', icon: Map, label: 'tabs.routes' },
  { key: 'buddy', to: '/buddy', icon: Users, label: 'tabs.buddy' },
  { key: 'profile', to: '/profile', icon: User, label: 'tabs.profile' },
] as const
</script>

<template>
  <nav class="tabbar" :aria-label="$t('tabs.home')">
    <RouterLink
      v-for="tab in tabs"
      :key="tab.key"
      :to="tab.to"
      class="tabbar__item"
      :class="{ 'tabbar__item--active': route.meta.tab === tab.key }"
      :aria-current="route.meta.tab === tab.key ? 'page' : undefined"
      :aria-label="$t(tab.label)"
    >
      <component :is="tab.icon" :size="22" :stroke-width="2.2" aria-hidden="true" />
      <span class="tabbar__label">{{ $t(tab.label) }}</span>
    </RouterLink>
  </nav>
</template>

<style scoped>
/* Floating pill; the active tab grows to show its label on a tinted pill. */
.tabbar {
  position: absolute;
  left: 16px;
  right: 16px;
  bottom: calc(16px + env(safe-area-inset-bottom));
  height: 64px;
  padding: 8px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 4px;
  border-radius: 32px;
  background: var(--surface);
  z-index: 10;
}
.tabbar__item {
  flex: 1;
  height: 48px;
  min-width: 48px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  border-radius: 24px;
  color: var(--text-faint);
  font-size: 14px;
  font-weight: 800;
  transition: background-color 0.2s ease;
}
.tabbar__item :deep(svg) { flex: none; }
.tabbar__label { display: none; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
/* The active tab sizes itself to its label (long English labels like "Walk Together" fit), the rest share what's left. */
.tabbar__item--active { flex: 0 1 auto; min-width: 112px; max-width: 62%; padding: 0 16px; background: color-mix(in srgb, var(--primary) 16%, var(--surface)); color: var(--primary-text); }
.tabbar__item--active .tabbar__label { display: inline; }
</style>
