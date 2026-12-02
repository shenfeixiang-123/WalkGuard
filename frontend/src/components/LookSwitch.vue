<script setup lang="ts">
// Compact language + day/night switch (Welcome page header).
import { Languages, Moon, Sun } from 'lucide-vue-next'
import { useAppStore } from '@/stores/app'

const app = useAppStore()
</script>

<template>
  <div class="look">
    <button
      type="button"
      class="look__btn"
      :aria-label="$t('settings.language')"
      @click="app.setLocale(app.locale === 'en' ? 'zh' : 'en')"
    >
      <Languages :size="16" aria-hidden="true" />
      {{ app.locale === 'en' ? '中文' : 'EN' }}
    </button>
    <button
      type="button"
      class="look__btn"
      :aria-label="$t('settings.theme')"
      @click="app.setTheme(app.theme === 'dark' ? 'light' : 'dark')"
    >
      <Sun v-if="app.theme === 'dark'" :size="16" aria-hidden="true" />
      <Moon v-else :size="16" aria-hidden="true" />
      {{ app.theme === 'dark' ? $t('settings.light') : $t('settings.dark') }}
    </button>
  </div>
</template>

<style scoped>
.look { display: flex; gap: 8px; }
.look__btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 38px;
  padding: 0 14px;
  border-radius: var(--radius-pill);
  border: 0;
  background: var(--surface);
  color: var(--text);
  font-size: 13px;
  font-weight: 700;
}
</style>
