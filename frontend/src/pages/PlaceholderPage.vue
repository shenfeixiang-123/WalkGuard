<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { Hammer } from 'lucide-vue-next'
import IconBadge from '@/components/IconBadge.vue'
import PageHeader from '@/components/PageHeader.vue'
import SwCard from '@/components/SwCard.vue'

const route = useRoute()
const titleKey = computed(() => route.meta.titleKey ?? 'tabs.home')
</script>

<template>
  <main class="page" :class="{ 'page--tabs': route.meta.tab }">
    <PageHeader :title="$t(titleKey)" back="/home" />
    <SwCard class="placeholder">
      <IconBadge :icon="Hammer" tone="warn" :size="56" round />
      <p class="title-md center">{{ $t('placeholder.planned', { n: route.meta.phase ?? 2 }) }}</p>
      <p class="text-muted center text-sm">{{ $t('placeholder.figma') }}</p>
    </SwCard>
  </main>
</template>

<style scoped>
.placeholder { align-items: center; padding: 32px 20px; }
</style>
