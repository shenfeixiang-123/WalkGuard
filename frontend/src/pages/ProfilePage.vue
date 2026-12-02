<script setup lang="ts">
// Figma 17 · Profile & settings (+ language and day/night theme)
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { CloudRain, Moon, Sun, SunMoon, Eye, GraduationCap, History, Home as HomeIcon, Languages, LogOut, Pencil, Plus, Sunset, Trash2 } from 'lucide-vue-next'
import { api, type Contact } from '@/api'
import IconBadge from '@/components/IconBadge.vue'
import ListRow from '@/components/ListRow.vue'
import SegmentedControl from '@/components/SegmentedControl.vue'
import SwButton from '@/components/SwButton.vue'
import SwCard from '@/components/SwCard.vue'
import SwChip from '@/components/SwChip.vue'
import SwSelect from '@/components/SwSelect.vue'
import SwToggle from '@/components/SwToggle.vue'
import UserAvatar from '@/components/UserAvatar.vue'
import type { Locale } from '@/i18n'
import { useAppStore, type ThemeMode } from '@/stores/app'
import { useFormat } from '@/composables/format'
import { useSessionStore } from '@/stores/session'
import { useToastStore } from '@/stores/toast'

const { t } = useI18n()
const fmt = useFormat()
const router = useRouter()
const app = useAppStore()
const session = useSessionStore()
const toast = useToastStore()

const contacts = ref<Contact[]>([])
const adding = ref(false)
const newName = ref('')
const newPhone = ref('')
const newEmail = ref('')


const viewers = computed(() => contacts.value.filter((c) => c.can_view_trips).map((c) => c.name))

const themeMode = computed<ThemeMode>({
  get: () => app.mode,
  set: (v) => {
    app.setMode(v)
    session.updatePrefs(v === 'auto' ? { auto_theme: true } : { theme: v, auto_theme: false })
  },
})
// "Auto: day from 07:39, night from 16:07" (today, at home)
const autoHint = computed(() => {
  const { sunrise, sunset } = app.todaySun
  if (!sunrise || !sunset) return ''
  return t('settings.autoHint', { sunrise: fmt.time(sunrise.toISOString()), sunset: fmt.time(sunset.toISOString()) })
})
const language = computed<Locale>({
  get: () => app.locale,
  set: (v) => {
    app.setLocale(v)
    session.updatePrefs({ language: v })
  },
})

// Each language is listed in its own name, so it can be found whatever language is showing.
const LANGUAGES: { value: Locale; label: string; lang: string }[] = [
  { value: 'zh', label: '简体中文', lang: 'zh-CN' },
  { value: 'en', label: 'English', lang: 'en' },
]

const sunsetReminder = computed({
  get: () => session.prefs?.sunset_reminder ?? true,
  set: (v: boolean) => session.updatePrefs({ sunset_reminder: v }),
})
const weatherAlerts = computed({
  get: () => session.prefs?.weather_alerts ?? true,
  set: (v: boolean) => session.updatePrefs({ weather_alerts: v }),
})

function relationText(c: Contact) {
  const rel = c.relation ? t(`relations.${c.relation}`) : ''
  return [rel, c.phone, c.is_primary ? t('profile.primary') : ''].filter(Boolean).join(' · ')
}

async function loadContacts() {
  contacts.value = await api.contacts()
}

async function addContact() {
  if (!newName.value.trim()) return
  await api.addContact({
    name: newName.value.trim(),
    email: newEmail.value.trim() || undefined,
    phone: newPhone.value.trim() || undefined,
    relation: 'friend',
  })
  newName.value = ''
  newPhone.value = ''
  newEmail.value = ''
  adding.value = false
  await loadContacts()
}

async function removeContact(c: Contact) {
  if (!window.confirm(t('profile.removeConfirm', { name: c.name }))) return
  await api.deleteContact(c.id)
  toast.show(`${c.name} ✓`)
  await loadContacts()
}

async function switchAccount() {
  await session.logout()
  router.push('/welcome')
}

onMounted(loadContacts)
</script>

<template>
  <main class="page page--tabs">
    <header class="row me-card">
      <UserAvatar :initial="session.user?.initial ?? '?'" :color="session.user?.avatar_color ?? '#3442B8'" :avatar="session.user?.avatar" :size="68" />
      <div class="stack who">
        <h1 class="title-lg">{{ session.user?.name }}</h1>
        <SwChip v-if="session.user?.uni_verified" tone="success" :icon="GraduationCap">{{ $t('profile.verified') }}</SwChip>
      </div>
      <RouterLink to="/profile/edit" class="edit-btn">
        <Pencil :size="16" aria-hidden="true" />{{ $t('profile.editProfile') }}
      </RouterLink>
    </header>

    <p class="section-label">{{ $t('profile.homeLocation') }}</p>
    <SwCard>
      <ListRow
        :icon="HomeIcon"
        to="/profile/edit#home"
        :title="session.user?.home_label ?? $t('profileEdit.notSet')"
        :subtitle="$t('profile.homeUsed')"
      />
    </SwCard>

    <p class="section-label">{{ $t('profile.trustedContacts') }}</p>
    <SwCard>
      <template v-for="c in contacts" :key="c.id">
        <ListRow :title="c.name" :subtitle="relationText(c)">
          <template #lead><UserAvatar :initial="c.initial" :color="c.avatar_color" :avatar="c.avatar" :size="36" /></template>
          <template #right>
            <button type="button" class="icon-btn" :aria-label="`${$t('common.delete')} ${c.name}`" @click="removeContact(c)">
              <Trash2 :size="18" aria-hidden="true" />
            </button>
          </template>
        </ListRow>
        <hr class="divider" />
      </template>

      <form v-if="adding" class="add-form" @submit.prevent="addContact">
        <input v-model="newName" class="field" :placeholder="$t('profile.contactName')" :aria-label="$t('profile.contactName')" required maxlength="60" />
        <input v-model="newEmail" class="field" type="email" :placeholder="$t('profile.contactEmail')" :aria-label="$t('profile.contactEmail')" maxlength="254" autocapitalize="off" />
        <input v-model="newPhone" class="field" :placeholder="$t('profile.contactPhone')" :aria-label="$t('profile.contactPhone')" maxlength="30" />
        <div class="row">
          <SwButton variant="secondary" size="sm" @click="adding = false">{{ $t('common.cancel') }}</SwButton>
          <SwButton type="submit" size="sm">{{ $t('common.add') }}</SwButton>
        </div>
      </form>
      <button v-else type="button" class="add-btn" @click="adding = true">
        <IconBadge :icon="Plus" :size="36" round />
        <span>{{ $t('profile.addContact') }}</span>
      </button>
    </SwCard>

    <p class="section-label">{{ $t('profile.locationSharing') }}</p>
    <SwCard>
      <ListRow
        :icon="Eye"
        tone="success"
        to="/sharing"
        :title="$t('profile.whoCanSee')"
        :subtitle="viewers.length ? $t('profile.whoCanSeeSub', { names: viewers.join(', ') }) : $t('profile.nobody')"
      />
      <hr class="divider" />
      <ListRow :icon="History" tone="muted" to="/trips" :title="$t('profile.tripsPrivacy')" :subtitle="$t('profile.tripsPrivacySub')" />
    </SwCard>

    <p class="section-label">{{ $t('profile.reminders') }}</p>
    <SwCard>
      <ListRow :icon="Sunset" tone="warn" :title="$t('profile.sunsetReminder')" :subtitle="$t('profile.sunsetReminderSub', { n: session.prefs?.sunset_offset_min ?? 30 })">
        <template #right><SwToggle v-model="sunsetReminder" :label="$t('profile.sunsetReminder')" /></template>
      </ListRow>
      <hr class="divider" />
      <ListRow :icon="CloudRain" tone="info" :title="$t('profile.weatherAlerts')" :subtitle="$t('profile.weatherAlertsSub')">
        <template #right><SwToggle v-model="weatherAlerts" :label="$t('profile.weatherAlerts')" /></template>
      </ListRow>
    </SwCard>

    <p class="section-label">{{ $t('profile.appearance') }}</p>
    <SwCard>
      <ListRow
        :icon="themeMode === 'auto' ? SunMoon : app.theme === 'dark' ? Moon : Sun"
        tone="warn"
        :title="$t('settings.appearance')"
        :subtitle="themeMode === 'auto' ? autoHint : undefined"
      />
      <SegmentedControl
        v-model="themeMode"
        class="look-seg"
        :label="$t('settings.theme')"
        :options="[
          { value: 'auto', label: $t('settings.auto') },
          { value: 'light', label: $t('settings.light') },
          { value: 'dark', label: $t('settings.dark') },
        ]"
      />
      <ListRow :icon="Languages" tone="info" :title="$t('settings.language')">
        <template #right>
          <SwSelect v-model="language" :options="LANGUAGES" :label="$t('settings.language')" />
        </template>
      </ListRow>
    </SwCard>

    <SwButton variant="ghost" :icon="LogOut" @click="switchAccount">{{ $t('profile.switchAccount') }}</SwButton>
  </main>
</template>

<style scoped>
/* Compact day/night switch on the right of the Appearance row */
.look-seg { margin-top: -4px; }
.look-seg :deep(.seg__item) { min-height: 38px; font-size: 14px; }
.me-card {
  flex-wrap: wrap;
  padding: 16px;
  border-radius: 28px;
  background: color-mix(in srgb, var(--lilac) 16%, var(--surface));
}
.me-card .edit-btn { background: var(--surface); }
.who { flex: 1; min-width: 0; gap: 6px; align-items: flex-start; }
.edit-btn {
  flex: none;
  align-self: flex-start;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 40px;
  padding: 0 14px;
  border-radius: var(--radius-pill);
  background: color-mix(in srgb, var(--primary) 14%, var(--surface));
  border: 0;
  color: var(--primary-text);
  font-size: 14px;
  font-weight: 700;
}
.icon-btn {
  width: 40px;
  height: 40px;
  border: 0;
  border-radius: 50%;
  display: grid;
  place-items: center;
  background: transparent;
  color: var(--text-faint);
}
.icon-btn:hover { color: var(--danger-text); background: var(--surface-2); }
.add-btn {
  display: flex;
  align-items: center;
  gap: 12px;
  min-height: var(--tap);
  border: 0;
  padding: 0;
  background: none;
  color: var(--primary-text);
  font-size: 15px;
  font-weight: 600;
}
.add-form { display: flex; flex-direction: column; gap: 8px; }
.field {
  min-height: 44px;
  padding: 0 14px;
  border-radius: 16px;
  border: 2px solid var(--border);
  background: var(--surface);
  outline: none;
}
.field:focus { border-color: var(--primary-text); }
</style>
