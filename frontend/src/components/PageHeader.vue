<script setup lang="ts">
import { useRouter } from 'vue-router'
import { ChevronLeft } from 'lucide-vue-next'

// `back` is only the fallback for when there's no previous page in the app
// (opened from the address bar, a refresh or a shared link).
// The header stays pinned to the top of the screen while the page scrolls (pass :sticky="false" to opt out).
const props = withDefaults(defineProps<{ title: string; back?: string; sticky?: boolean }>(), { sticky: true })
const router = useRouter()

function goBack() {
  // Vue Router records the previous in-app location in history.state.back.
  const state = window.history.state as { back?: string | null } | null
  if (state?.back) router.back()
  else router.push(props.back ?? '/home')
}
</script>

<template>
  <header class="page-header" :class="{ 'page-header--sticky': sticky }">
    <button type="button" class="page-header__back" :aria-label="$t('common.back')" @click="goBack">
      <ChevronLeft :size="22" aria-hidden="true" />
    </button>
    <h1 class="title-lg">{{ title }}</h1>
    <span class="page-header__right"><slot /></span>
  </header>
</template>

<style scoped>
.page-header { display: flex; align-items: center; gap: 12px; }
/* Pinned: spans the page's padding and covers content scrolling underneath. */
.page-header--sticky {
  position: sticky;
  top: 0;
  z-index: 5;
  margin: calc(-16px - env(safe-area-inset-top)) calc(-1 * var(--page-x)) -12px;
  padding: calc(16px + env(safe-area-inset-top)) var(--page-x) 12px;
  background: var(--bg);
}
.page-header__back {
  flex: none;
  width: 44px;
  height: 44px;
  border-radius: 50%;
  border: 0;
  display: grid;
  place-items: center;
  background: var(--surface);
  color: var(--text);
}
.page-header__right { margin-left: auto; }
</style>
