<script setup lang="ts">
import { computed, ref, useId } from 'vue'
import { Eye, EyeOff } from 'lucide-vue-next'

const model = defineModel<string>({ required: true })
const props = withDefaults(
  defineProps<{
    label: string
    type?: 'text' | 'email' | 'password' | 'search'
    autocomplete?: string
    placeholder?: string
    hint?: string
    error?: string
    required?: boolean
    minlength?: number
    maxlength?: number
  }>(),
  { type: 'text' },
)

const id = useId()
const reveal = ref(false)
const inputType = computed(() => (props.type === 'password' && reveal.value ? 'text' : props.type))
</script>

<template>
  <div class="tf" :class="{ 'tf--error': error }">
    <label :for="id" class="tf__label">{{ label }}</label>
    <div class="tf__box">
      <input
        :id="id"
        v-model="model"
        class="tf__input"
        :type="inputType"
        :autocomplete="autocomplete"
        :placeholder="placeholder"
        :required="required"
        :minlength="minlength"
        :maxlength="maxlength"
        :aria-invalid="error ? true : undefined"
        :aria-describedby="hint || error ? `${id}-help` : undefined"
        autocapitalize="off"
        spellcheck="false"
      />
      <button
        v-if="type === 'password'"
        type="button"
        class="tf__eye"
        :aria-label="reveal ? $t('auth.hide') : $t('auth.show')"
        @click="reveal = !reveal"
      >
        <EyeOff v-if="reveal" :size="18" aria-hidden="true" />
        <Eye v-else :size="18" aria-hidden="true" />
      </button>
    </div>
    <p v-if="error || hint" :id="`${id}-help`" class="tf__help">{{ error || hint }}</p>
  </div>
</template>

<style scoped>
.tf { display: flex; flex-direction: column; gap: 6px; }
.tf__label { font-size: 13px; font-weight: 700; color: var(--text); }
.tf__box { position: relative; }
.tf__input {
  width: 100%;
  min-height: 52px;
  padding: 0 16px;
  border-radius: 16px;
  border: 2px solid var(--border);
  background: var(--surface);
  color: var(--text);
  font-size: 16px; /* 16px stops iOS zooming into the field */
  outline: none;
}
.tf__input:focus { border-color: var(--primary-text); }
.tf--error .tf__input { border-color: var(--danger-text); }
.tf__eye {
  position: absolute;
  right: 4px;
  top: 50%;
  transform: translateY(-50%);
  width: 44px;
  height: 44px;
  border: 0;
  border-radius: 12px;
  display: grid;
  place-items: center;
  background: transparent;
  color: var(--text-muted);
}
.tf__help { font-size: 12px; color: var(--text-faint); }
.tf--error .tf__help { color: var(--danger-text); }
</style>
