<script setup lang="ts">
// Sign-up + what WalkGuard needs (Figma 01 permissions list).
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { Bell, MapPin, UserPlus, Users } from 'lucide-vue-next'
import ListRow from '@/components/ListRow.vue'
import PageHeader from '@/components/PageHeader.vue'
import SwButton from '@/components/SwButton.vue'
import SwCard from '@/components/SwCard.vue'
import SpotArt from '@/components/art/SpotArt.vue'
import TextField from '@/components/TextField.vue'
import { useAuthError } from '@/composables/authError'
import { useSessionStore } from '@/stores/session'

const router = useRouter()
const session = useSessionStore()
const describe = useAuthError()

const name = ref('')
const email = ref('')
const password = ref('')
const busy = ref(false)
const error = ref('')

async function create() {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    await session.register(name.value.trim(), email.value.trim(), password.value)
    router.push({ path: '/profile/edit', query: { welcome: '1' } })
  } catch (err) {
    error.value = describe(err)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <main class="page">
    <PageHeader :title="$t('auth.createTitle')" back="/welcome" />
    <div class="banner">
      <SpotArt kind="shield" :size="64" />
      <p class="text-sm">{{ $t('welcome.tagline') }}</p>
    </div>

    <form class="stack form" novalidate @submit.prevent="create">
      <TextField v-model="name" :label="$t('auth.name')" autocomplete="name" required :maxlength="60" />
      <TextField
        v-model="email"
        :label="$t('auth.email')"
        type="email"
        autocomplete="email"
        required
        placeholder="name@bham.ac.uk"
        :hint="$t('auth.uniHint')"
      />
      <TextField
        v-model="password"
        :label="$t('auth.password')"
        type="password"
        autocomplete="new-password"
        required
        :minlength="8"
        :hint="$t('auth.passwordRule')"
      />
      <p v-if="error" class="error" role="alert">{{ error }}</p>
      <SwButton
        type="submit"
        :icon="UserPlus"
        :loading="busy"
        :disabled="!name.trim() || !email.includes('@') || password.length < 8"
      >
        {{ busy ? $t('auth.creating') : $t('auth.signUp') }}
      </SwButton>
      <p class="center text-sm text-muted">
        {{ $t('auth.haveAccount') }}
        <RouterLink to="/welcome" class="link">{{ $t('auth.signIn') }}</RouterLink>
      </p>
    </form>

    <p class="section-label">{{ $t('welcome.needs') }}</p>
    <SwCard>
      <ListRow :icon="MapPin" tone="info" :title="$t('welcome.location')" :subtitle="$t('welcome.locationDesc')" />
      <hr class="divider" />
      <ListRow :icon="Bell" tone="warn" :title="$t('welcome.notifications')" :subtitle="$t('welcome.notificationsDesc')" />
      <hr class="divider" />
      <ListRow :icon="Users" tone="success" :title="$t('welcome.contacts')" :subtitle="$t('welcome.contactsDesc')" />
    </SwCard>
  </main>
</template>

<style scoped>
.banner {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 14px 16px 14px 14px;
  border-radius: var(--radius-card);
  background: color-mix(in srgb, var(--success) 14%, var(--surface));
}
.banner p { flex: 1; font-weight: 600; line-height: 1.4; }
.form { gap: 14px; }
.error { color: var(--danger-text); font-size: 14px; font-weight: 600; }
.link { color: var(--primary-text); font-weight: 600; }
</style>
