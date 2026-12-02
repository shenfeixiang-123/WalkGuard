<script setup lang="ts">
import { useToastStore } from '@/stores/toast'
const toast = useToastStore()
</script>

<template>
  <Transition name="toast">
    <div v-if="toast.message" class="toast" role="status" aria-live="polite">{{ toast.message }}</div>
  </Transition>
</template>

<style scoped>
.toast {
  position: absolute;
  left: 20px;
  right: 20px;
  top: calc(16px + env(safe-area-inset-top));
  z-index: 50;
  padding: 14px 18px;
  border-radius: 20px;
  background: var(--text);
  color: var(--bg);
  font-size: 14px;
  font-weight: 700;
  text-align: center;
}
.toast-enter-active, .toast-leave-active { transition: opacity 0.2s ease, transform 0.2s ease; }
.toast-enter-from, .toast-leave-to { opacity: 0; transform: translateY(-8px); }
</style>
