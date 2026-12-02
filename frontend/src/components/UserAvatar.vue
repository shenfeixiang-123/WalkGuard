<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { HAIRS, SKINS, defaultFace, parseFace, photoUrl } from './art/avatar'

// Flat illustrated head-and-shoulders avatar, or the person's uploaded photo.
// The person's colour becomes their top; without a chosen face, skin/hair come from their initial.
const props = withDefaults(
  defineProps<{ initial: string; color: string; avatar?: string | null; size?: number; dim?: boolean }>(),
  { avatar: null, size: 40 },
)

const photo = computed(() => photoUrl(props.avatar))
const photoFailed = ref(false)
watch(photo, () => (photoFailed.value = false))

const face = computed(() => {
  const f = parseFace(props.avatar) ?? defaultFace(props.initial, props.color)
  return { skin: SKINS[f.skin], hair: HAIRS[f.hair], style: f.style }
})
const symbol = computed(() => !parseFace(props.avatar) && !/[A-Za-z]/.test(props.initial || '?'))
</script>

<template>
  <img
    v-if="photo && !photoFailed"
    class="avatar avatar--photo"
    :class="{ 'avatar--dim': dim }"
    :src="photo"
    :width="size"
    :height="size"
    alt=""
    aria-hidden="true"
    :style="{ '--av': color }"
    @error="photoFailed = true"
  />
  <svg
    v-else
    class="avatar"
    :class="{ 'avatar--dim': dim }"
    :width="size"
    :height="size"
    viewBox="0 0 48 48"
    aria-hidden="true"
    :style="{ '--av': color }"
  >
    <circle cx="24" cy="24" r="24" class="avatar__bg" />
    <text v-if="symbol" x="24" y="31" text-anchor="middle" class="avatar__sym">{{ (initial || '?').toUpperCase() }}</text>
    <template v-else>
      <!-- hair behind the head: long hair or a ponytail -->
      <path v-if="face.style === 3" d="M13.5 23 C13 12 35 12 34.5 23 L36 37 C30 39 18 39 12 37 Z" :fill="face.hair" />
      <circle v-if="face.style === 1" cx="14" cy="27" r="5" :fill="face.hair" />
      <path d="M9 48 C10 37 17 33 24 33 C31 33 38 37 39 48 Z" :fill="color" />
      <rect x="21" y="27" width="6" height="7" :fill="face.skin" />
      <circle cx="24" cy="22" r="9.5" :fill="face.skin" />
      <path d="M14.3 21 A9.8 9.8 0 0 1 33.6 19.5 C 30 14.5, 19 14, 14.3 21 Z" :fill="face.hair" />
      <circle v-if="face.style === 2" cx="24" cy="11" r="5" :fill="face.hair" />
    </template>
  </svg>
</template>

<style scoped>
.avatar { display: block; flex: none; border-radius: 50%; overflow: hidden; }
.avatar--photo { object-fit: cover; background: color-mix(in srgb, var(--av) 22%, var(--surface)); }
.avatar__bg { fill: color-mix(in srgb, var(--av) 22%, var(--surface)); }
.avatar__sym { fill: var(--av); font: 800 22px var(--font); }
.avatar--dim { opacity: 0.45; }
</style>
