<script setup lang="ts" generic="T extends string">
const model = defineModel<T>({ required: true })
defineProps<{ options: { value: T; label: string }[]; label: string }>()
</script>

<template>
  <div class="seg" role="tablist" :aria-label="label">
    <button
      v-for="opt in options"
      :key="opt.value"
      type="button"
      role="tab"
      class="seg__item"
      :class="{ 'seg__item--active': model === opt.value }"
      :aria-selected="model === opt.value"
      @click="model = opt.value"
    >
      {{ opt.label }}
    </button>
  </div>
</template>

<style scoped>
.seg {
  display: flex;
  gap: 4px;
  padding: 4px;
  border-radius: 18px;
  background: var(--surface-2);
}
.seg__item {
  flex: 1;
  min-height: 40px;
  border: 0;
  border-radius: 14px;
  background: transparent;
  color: var(--text-muted);
  font-size: 14px;
  font-weight: 700;
}
.seg__item--active { background: var(--primary); color: var(--on-primary); }
</style>
