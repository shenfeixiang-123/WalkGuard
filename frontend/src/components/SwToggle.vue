<script setup lang="ts">
const model = defineModel<boolean>({ required: true })
defineProps<{ label: string; disabled?: boolean }>()
</script>

<template>
  <button
    type="button"
    role="switch"
    class="toggle"
    :class="{ 'toggle--on': model }"
    :aria-checked="model"
    :aria-label="label"
    :disabled="disabled"
    @click="model = !model"
  >
    <span class="toggle__knob" />
  </button>
</template>

<style scoped>
.toggle {
  flex: none;
  position: relative;
  width: 52px;
  height: 32px;
  border-radius: 16px;
  border: 0;
  padding: 0;
  background: var(--surface-2);
  transition: background-color 0.2s ease;
}
.toggle--on { background: var(--primary); }
.toggle__knob {
  position: absolute;
  top: 3px;
  left: 3px;
  width: 26px;
  height: 26px;
  border-radius: 50%;
  background: #fff;
  transition: transform 0.2s ease;
}
.toggle--on .toggle__knob { transform: translateX(20px); }
.toggle:disabled { opacity: 0.5; }
</style>
