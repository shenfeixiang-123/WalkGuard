<script setup lang="ts">
// Change your avatar: keep the original illustrated face, customise it, or upload a photo.
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { Check, ImagePlus } from 'lucide-vue-next'
import { api } from '@/api'
import BottomSheet from '@/components/BottomSheet.vue'
import SegmentedControl from '@/components/SegmentedControl.vue'
import SwButton from '@/components/SwButton.vue'
import UserAvatar from '@/components/UserAvatar.vue'
import { AVATAR_COLORS, HAIRS, SKINS, STYLE_COUNT, defaultFace, faceValue, parseFace, photoUrl, type Face } from '@/components/art/avatar'
import { useSessionStore } from '@/stores/session'
import { useToastStore } from '@/stores/toast'

const open = defineModel<boolean>('open', { required: true })
const { t } = useI18n()
const session = useSessionStore()
const toast = useToastStore()

const STYLE_KEYS = ['short', 'pony', 'bun', 'long'] as const
const PHOTO_SIZE = 320

const mode = ref<'face' | 'photo'>('face')
const useOriginal = ref(true)
const face = ref<Face>({ skin: 0, hair: 0, style: 0 })
const color = ref('#3442B8')
const pendingPhoto = ref<string | null>(null)
const photoError = ref(false)
const reading = ref(false)
const saving = ref(false)

const user = computed(() => session.user)
const originalColor = computed(() => user.value?.avatar_color ?? '#3442B8')
const currentPhoto = computed(() => photoUrl(user.value?.avatar))

// Reset the draft from the saved avatar each time the sheet opens.
watch(open, (isOpen) => {
  if (!isOpen || !user.value) return
  const u = user.value
  const custom = parseFace(u.avatar)
  mode.value = photoUrl(u.avatar) ? 'photo' : 'face'
  useOriginal.value = !custom
  face.value = custom ?? defaultFace(u.initial, u.avatar_color)
  color.value = u.avatar_color
  pendingPhoto.value = null
  photoError.value = false
})

const previewAvatar = computed(() => {
  if (mode.value === 'photo') return null
  return useOriginal.value ? null : faceValue(face.value)
})
const previewPhoto = computed(() => (mode.value === 'photo' ? pendingPhoto.value ?? currentPhoto.value : null))

/** Editing anything turns the original face into an explicit one, starting from how it looks now. */
function edit(change: Partial<Face>) {
  face.value = { ...face.value, ...change }
  useOriginal.value = false
}
function pickColor(c: string) {
  if (useOriginal.value) {
    // The original face is picked from the colour too: pin it first so only the clothes change.
    face.value = defaultFace(user.value?.initial ?? '?', originalColor.value)
    useOriginal.value = false
  }
  color.value = c
}
function backToOriginal() {
  useOriginal.value = true
  color.value = originalColor.value
  face.value = defaultFace(user.value?.initial ?? '?', originalColor.value)
}

const styleAvatar = (style: number) => faceValue({ ...face.value, style })

async function onFile(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return
  photoError.value = false
  reading.value = true
  try {
    pendingPhoto.value = await squarePhoto(file)
  } catch {
    photoError.value = true
  } finally {
    reading.value = false
  }
}

/** Centre-crops the photo to a square and shrinks it to 320 px JPEG before upload. */
async function squarePhoto(file: File): Promise<string> {
  const url = URL.createObjectURL(file)
  try {
    const img = new Image()
    img.src = url
    await img.decode()
    const side = Math.min(img.naturalWidth, img.naturalHeight)
    if (!side) throw new Error('empty image')
    const canvas = document.createElement('canvas')
    canvas.width = canvas.height = PHOTO_SIZE
    const ctx = canvas.getContext('2d')
    if (!ctx) throw new Error('no canvas')
    ctx.drawImage(img, (img.naturalWidth - side) / 2, (img.naturalHeight - side) / 2, side, side, 0, 0, PHOTO_SIZE, PHOTO_SIZE)
    return canvas.toDataURL('image/jpeg', 0.85)
  } finally {
    URL.revokeObjectURL(url)
  }
}

const canSave = computed(() => (mode.value === 'photo' ? !!(pendingPhoto.value || currentPhoto.value) : true))

async function save() {
  if (!canSave.value || saving.value) return
  saving.value = true
  try {
    let updated
    if (mode.value === 'photo') {
      if (!pendingPhoto.value) {
        open.value = false // keeping the photo already saved
        return
      }
      updated = await api.uploadAvatarPhoto(pendingPhoto.value)
    } else {
      updated = await api.setAvatar(useOriginal.value ? null : faceValue(face.value), color.value !== originalColor.value ? color.value : undefined)
    }
    session.setUser(updated)
    toast.show(t('avatar.saved'))
    open.value = false
  } catch {
    photoError.value = mode.value === 'photo'
    if (mode.value !== 'photo') toast.show(t('common.error'))
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <BottomSheet v-model:open="open" :label="$t('avatar.title')">
    <h2 class="title-lg">{{ $t('avatar.title') }}</h2>

    <div class="preview">
      <img v-if="previewPhoto" class="preview__photo" :src="previewPhoto" alt="" width="104" height="104" />
      <UserAvatar v-else :initial="user?.initial ?? '?'" :color="color" :avatar="previewAvatar" :size="104" />
    </div>

    <SegmentedControl
      v-model="mode"
      :label="$t('avatar.title')"
      :options="[
        { value: 'face', label: $t('avatar.illustrated') },
        { value: 'photo', label: $t('avatar.photo') },
      ]"
    />

    <template v-if="mode === 'face'">
      <button type="button" class="original" :class="{ 'original--on': useOriginal }" :aria-pressed="useOriginal" @click="backToOriginal">
        <UserAvatar :initial="user?.initial ?? '?'" :color="originalColor" :size="40" />
        <span class="original__text">{{ $t('avatar.original') }}</span>
        <Check v-if="useOriginal" :size="20" aria-hidden="true" />
      </button>

      <p class="section-label">{{ $t('avatar.hairStyle') }}</p>
      <div class="options">
        <button
          v-for="(key, i) in STYLE_KEYS.slice(0, STYLE_COUNT)"
          :key="key"
          type="button"
          class="style"
          :class="{ 'style--on': !useOriginal && face.style === i }"
          :aria-pressed="!useOriginal && face.style === i"
          @click="edit({ style: i })"
        >
          <UserAvatar :initial="user?.initial ?? '?'" :color="color" :avatar="styleAvatar(i)" :size="48" />
          <span>{{ $t(`avatar.styles.${key}`) }}</span>
        </button>
      </div>

      <p class="section-label">{{ $t('avatar.skin') }}</p>
      <div class="swatches">
        <button
          v-for="(c, i) in SKINS"
          :key="c"
          type="button"
          class="swatch"
          :class="{ 'swatch--on': !useOriginal && face.skin === i }"
          :style="{ background: c }"
          :aria-label="`${$t('avatar.skin')} ${i + 1}`"
          :aria-pressed="!useOriginal && face.skin === i"
          @click="edit({ skin: i })"
        />
      </div>

      <p class="section-label">{{ $t('avatar.hairColor') }}</p>
      <div class="swatches">
        <button
          v-for="(c, i) in HAIRS"
          :key="c"
          type="button"
          class="swatch"
          :class="{ 'swatch--on': !useOriginal && face.hair === i }"
          :style="{ background: c }"
          :aria-label="`${$t('avatar.hairColor')} ${i + 1}`"
          :aria-pressed="!useOriginal && face.hair === i"
          @click="edit({ hair: i })"
        />
      </div>

      <p class="section-label">{{ $t('avatar.top') }}</p>
      <div class="swatches">
        <button
          v-for="(c, i) in AVATAR_COLORS"
          :key="c"
          type="button"
          class="swatch"
          :class="{ 'swatch--on': color.toLowerCase() === c.toLowerCase() }"
          :style="{ background: c }"
          :aria-label="`${$t('avatar.top')} ${i + 1}`"
          :aria-pressed="color.toLowerCase() === c.toLowerCase()"
          @click="pickColor(c)"
        />
      </div>
    </template>

    <template v-else>
      <label class="upload">
        <input class="visually-hidden" type="file" accept="image/jpeg,image/png,image/webp,image/*" @change="onFile" />
        <ImagePlus :size="20" aria-hidden="true" />
        {{ reading ? $t('common.loading') : previewPhoto ? $t('avatar.changePhoto') : $t('avatar.choosePhoto') }}
      </label>
      <p class="text-xs text-muted">{{ $t('avatar.photoHint') }}</p>
      <p v-if="photoError" class="text-sm error" role="alert">{{ $t('avatar.badPhoto') }}</p>
    </template>

    <SwButton :loading="saving" :disabled="!canSave || reading" @click="save">
      {{ saving ? $t('profileEdit.saving') : $t('profileEdit.save') }}
    </SwButton>
    <SwButton variant="ghost" @click="open = false">{{ $t('common.cancel') }}</SwButton>
  </BottomSheet>
</template>

<style scoped>
.preview { display: grid; place-items: center; padding: 4px 0; }
.preview__photo { width: 104px; height: 104px; border-radius: 50%; object-fit: cover; display: block; }
.original {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
  min-height: 56px;
  padding: 8px 14px 8px 8px;
  border-radius: 18px;
  border: 2.5px solid transparent;
  background: var(--surface);
  color: var(--primary-text);
  text-align: left;
}
.original--on { border-color: var(--primary); }
.original__text { flex: 1; color: var(--text); font-weight: 700; }
.options { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; }
.style {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  padding: 8px 4px;
  border-radius: 18px;
  border: 2.5px solid transparent;
  background: var(--surface);
  color: var(--text);
  font-size: 12px;
  font-weight: 700;
}
.style--on { border-color: var(--primary); }
.swatches { display: flex; flex-wrap: wrap; gap: 10px; }
.swatch {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  border: 3px solid var(--bg);
  box-shadow: 0 0 0 2px transparent;
  padding: 0;
}
.swatch--on { box-shadow: 0 0 0 2.5px var(--primary); }
.upload {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  min-height: 54px;
  border-radius: var(--radius-btn);
  background: color-mix(in srgb, var(--primary) 14%, var(--surface));
  color: var(--primary-text);
  font-weight: 700;
  cursor: pointer;
}
.upload:focus-within { outline: 3px solid var(--primary-text); outline-offset: 2px; }
.error { color: var(--danger-text); font-weight: 600; }
</style>
