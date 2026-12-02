<script setup lang="ts">
// Modal sheet rising from the bottom of the phone (weather alert, safety check…).
const open = defineModel<boolean>('open', { required: true })
defineProps<{ label: string }>()
</script>

<template>
  <Teleport defer to="#overlay-root">
  <Transition name="sheet">
    <div v-if="open" class="sheet-overlay" @click.self="open = false">
      <section class="sheet" role="dialog" aria-modal="true" :aria-label="label">
        <span class="sheet__grabber" aria-hidden="true" />
        <slot />
      </section>
    </div>
  </Transition>
  </Teleport>
</template>

<style scoped>
.sheet-overlay {
  position: absolute;
  inset: 0;
  z-index: 30;
  display: flex;
  align-items: flex-end;
  background: var(--overlay);
}
.sheet {
  width: 100%;
  max-height: 88%;
  overflow-y: auto;
  padding: 12px var(--page-x) calc(28px + env(safe-area-inset-bottom));
  display: flex;
  flex-direction: column;
  gap: 14px;
  background: var(--bg);
  border-radius: 32px 32px 0 0;
}
.sheet__grabber {
  align-self: center;
  width: 44px;
  height: 5px;
  border-radius: 3px;
  background: var(--border);
}
.sheet-enter-active, .sheet-leave-active { transition: opacity 0.2s ease; }
.sheet-enter-active .sheet, .sheet-leave-active .sheet { transition: transform 0.25s ease; }
.sheet-enter-from, .sheet-leave-to { opacity: 0; }
.sheet-enter-from .sheet, .sheet-leave-to .sheet { transform: translateY(40px); }
</style>
