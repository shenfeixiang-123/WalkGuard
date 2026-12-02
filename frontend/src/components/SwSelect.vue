<script setup lang="ts" generic="T extends string">
// App-styled dropdown (replaces the browser's native <select> menu).
// Keyboard: Enter/Space/↓ opens, ↑↓ move, Enter picks, Esc closes.
import { computed, nextTick, onBeforeUnmount, ref } from 'vue'
import { Check, ChevronDown } from 'lucide-vue-next'

const model = defineModel<T>({ required: true })
const props = defineProps<{ options: { value: T; label: string; lang?: string }[]; label: string }>()

const open = ref(false)
const upward = ref(false)
const active = ref(0)
const root = ref<HTMLElement | null>(null)
const button = ref<HTMLButtonElement | null>(null)
const items = ref<HTMLButtonElement[]>([])
const uid = `sel-${Math.random().toString(36).slice(2, 8)}`

const current = computed(() => props.options.find((o) => o.value === model.value))

function onOutside(e: PointerEvent) {
  if (root.value && !root.value.contains(e.target as Node)) close(false)
}

async function show(fromKeyboard = false) {
  if (open.value) return
  // Open upwards when there isn't room below (e.g. near the bottom of the screen).
  const rect = button.value?.getBoundingClientRect()
  const frame = button.value?.closest('.device')?.getBoundingClientRect()
  const needed = props.options.length * 48 + 24
  upward.value = !!rect && !!frame && frame.bottom - rect.bottom < needed && rect.top - frame.top > needed
  active.value = Math.max(0, props.options.findIndex((o) => o.value === model.value))
  open.value = true
  document.addEventListener('pointerdown', onOutside, true)
  if (!fromKeyboard) return
  await nextTick()
  items.value[active.value]?.focus()
}

function close(refocus = true) {
  if (!open.value) return
  open.value = false
  document.removeEventListener('pointerdown', onOutside, true)
  if (refocus) button.value?.focus()
}

function pick(value: T, e: MouseEvent) {
  model.value = value
  close(e.detail === 0) // detail 0 = chosen with Enter/Space: give focus back to the button
}

function move(step: number) {
  const n = props.options.length
  active.value = (active.value + step + n) % n
  items.value[active.value]?.focus()
}

onBeforeUnmount(() => document.removeEventListener('pointerdown', onOutside, true))
</script>

<template>
  <div ref="root" class="sel" @keydown.esc="close()">
    <button
      ref="button"
      type="button"
      class="sel__btn"
      :class="{ 'sel__btn--open': open }"
      aria-haspopup="listbox"
      :aria-expanded="open"
      :aria-controls="uid"
      :aria-label="`${label}: ${current?.label ?? ''}`"
      @click="open ? close(false) : show($event.detail === 0)"
      @keydown.down.prevent="show(true)"
      @keydown.up.prevent="show(true)"
    >
      <span :lang="current?.lang">{{ current?.label }}</span>
      <ChevronDown :size="16" :stroke-width="2.4" class="sel__chev" aria-hidden="true" />
    </button>

    <Transition name="sel-pop">
      <ul
        v-if="open"
        :id="uid"
        class="sel__menu"
        :class="{ 'sel__menu--up': upward }"
        role="listbox"
        :aria-label="label"
        @keydown.down.prevent="move(1)"
        @keydown.up.prevent="move(-1)"
        @keydown.esc.prevent="close()"
        @keydown.tab="close(false)"
      >
        <li v-for="(o, i) in options" :key="o.value" role="presentation">
          <button
            :ref="(el) => { if (el) items[i] = el as HTMLButtonElement }"
            type="button"
            role="option"
            class="sel__item"
            :class="{ 'sel__item--on': o.value === model }"
            :aria-selected="o.value === model"
            :lang="o.lang"
            @click="pick(o.value, $event)"
            @focus="active = i"
          >
            <span>{{ o.label }}</span>
            <Check v-if="o.value === model" :size="18" :stroke-width="2.6" aria-hidden="true" />
          </button>
        </li>
      </ul>
    </Transition>
  </div>
</template>

<style scoped>
.sel { position: relative; display: inline-block; }
.sel__btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 40px;
  padding: 0 12px 0 14px;
  border-radius: var(--radius-pill);
  border: 0;
  background: color-mix(in srgb, var(--primary) 14%, var(--surface));
  color: var(--primary-text);
  font-size: 14px;
  font-weight: 700;
}
.sel__chev { transition: transform 0.2s ease; }
.sel__btn--open .sel__chev { transform: rotate(180deg); }

.sel__menu {
  position: absolute;
  right: 0;
  top: calc(100% + 8px);
  z-index: 20;
  min-width: 168px;
  margin: 0;
  padding: 6px;
  list-style: none;
  border-radius: 20px;
  background: var(--surface);
  border: 2px solid var(--border);
  transform-origin: top right;
}
.sel__menu--up { top: auto; bottom: calc(100% + 8px); transform-origin: bottom right; }
.sel__item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  width: 100%;
  min-height: 44px;
  padding: 0 12px 0 14px;
  border: 0;
  border-radius: 14px;
  background: none;
  color: var(--text);
  font-size: 15px;
  font-weight: 600;
  text-align: left;
}
.sel__item:hover, .sel__item:focus-visible { background: var(--surface-2); outline: none; }
.sel__item--on { background: color-mix(in srgb, var(--primary) 14%, var(--surface)); color: var(--primary-text); font-weight: 800; }
.sel__item--on:hover, .sel__item--on:focus-visible { background: color-mix(in srgb, var(--primary) 20%, var(--surface)); }

.sel-pop-enter-active, .sel-pop-leave-active { transition: opacity 0.16s ease, transform 0.18s cubic-bezier(0.22, 0.8, 0.24, 1); }
.sel-pop-enter-from, .sel-pop-leave-to { opacity: 0; transform: scale(0.94) translateY(-4px); }
.sel__menu--up.sel-pop-enter-from, .sel__menu--up.sel-pop-leave-to { transform: scale(0.94) translateY(4px); }
</style>
