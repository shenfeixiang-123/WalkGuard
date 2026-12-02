<script setup lang="ts">
// Figma 01 · Welcome — now a real sign-in (email + password) with demo shortcuts.
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Lock, LogIn, ShieldCheck, UserPlus, WifiOff } from 'lucide-vue-next'
import { api, type DemoAccount } from '@/api'
import SceneArt from '@/components/art/SceneArt.vue'
import ListRow from '@/components/ListRow.vue'
import LookSwitch from '@/components/LookSwitch.vue'
import SwButton from '@/components/SwButton.vue'
import SwCard from '@/components/SwCard.vue'
import TextField from '@/components/TextField.vue'
import UserAvatar from '@/components/UserAvatar.vue'
import { useAuthError } from '@/composables/authError'
import { useAppStore } from '@/stores/app'
import { useSessionStore } from '@/stores/session'

const router = useRouter()
const route = useRoute()
const session = useSessionStore()
const app = useAppStore()
const describe = useAuthError()

const email = ref('')
const password = ref('')
const busy = ref(false)
const error = ref('')
const serverDown = ref(false)

const demo = ref<{ password: string; accounts: DemoAccount[] } | null>(null)

async function loadDemo() {
  serverDown.value = false
  try {
    const res = await api.demoAccounts()
    demo.value = res.enabled && res.password ? { password: res.password, accounts: res.accounts } : null
  } catch {
    serverDown.value = true
  }
}

async function signIn() {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    await session.login(email.value, password.value)
    const next = typeof route.query.next === 'string' && route.query.next.startsWith('/') ? route.query.next : '/home'
    router.push(next)
  } catch (err) {
    error.value = describe(err)
  } finally {
    busy.value = false
  }
}

function useDemo(account: DemoAccount) {
  if (!demo.value) return
  email.value = account.email
  password.value = demo.value.password
  signIn()
}

onMounted(loadDemo)
</script>

<template>
  <main class="page welcome">
    <div class="row row--between">
      <span class="logo"><span class="logo__mark" aria-hidden="true"><ShieldCheck :size="18" :stroke-width="2.6" /></span>WalkGuard</span>
      <LookSwitch />
    </div>

    <div class="hero-art">
      <SceneArt :night="app.theme === 'dark'" />
    </div>

    <div class="stack hero">
      <h1 class="title-xl">{{ $t('welcome.headline') }}</h1>
      <p class="text-muted">{{ $t('welcome.tagline') }}</p>
    </div>

    <SwCard v-if="serverDown" tone="danger">
      <ListRow :icon="WifiOff" tone="danger" :title="$t('welcome.serverDown')" :subtitle="$t('welcome.serverDownHint')" />
      <SwButton variant="secondary" @click="loadDemo">{{ $t('common.retry') }}</SwButton>
    </SwCard>

    <form class="stack form" novalidate @submit.prevent="signIn">
      <TextField v-model="email" :label="$t('auth.email')" type="email" autocomplete="username" required placeholder="name@bham.ac.uk" />
      <TextField v-model="password" :label="$t('auth.password')" type="password" autocomplete="current-password" required />
      <p v-if="error" class="error" role="alert">{{ error }}</p>
      <SwButton type="submit" :icon="LogIn" :loading="busy" :disabled="!email || !password">
        {{ busy ? $t('auth.signingIn') : $t('auth.signIn') }}
      </SwButton>
      <div class="or" aria-hidden="true"><span>{{ $t('auth.newHere') }}</span></div>
      <RouterLink to="/register" custom v-slot="{ navigate }">
        <SwButton variant="secondary" :icon="UserPlus" @click="navigate">{{ $t('auth.signUp') }}</SwButton>
      </RouterLink>
    </form>

    <template v-if="demo">
      <p class="section-label">{{ $t('auth.demoTitle') }}</p>
      <SwCard>
        <p class="text-xs text-muted">{{ $t('auth.demoHint', { pw: demo.password }) }}</p>
        <template v-for="(account, i) in demo.accounts" :key="account.email">
          <hr v-if="i > 0" class="divider" />
          <button type="button" class="account" :disabled="busy" @click="useDemo(account)">
            <ListRow :title="account.name" :subtitle="account.email" chevron>
              <template #lead><UserAvatar :initial="account.initial" :color="account.avatar_color" :avatar="account.avatar" :size="36" /></template>
            </ListRow>
          </button>
        </template>
      </SwCard>
    </template>

    <p class="row note text-faint text-xs"><Lock :size="14" aria-hidden="true" />{{ $t('welcome.privacyNote') }}</p>
  </main>
</template>

<style scoped>
.logo {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 6px 14px 6px 6px;
  border-radius: var(--radius-pill);
  background: var(--surface);
  font-size: 16px;
  font-weight: 800;
  letter-spacing: -0.01em;
}
.logo__mark {
  width: 30px;
  height: 30px;
  border-radius: 50%;
  display: grid;
  place-items: center;
  background: var(--primary);
  color: var(--on-primary);
}
.hero-art {
  height: 196px;
  border-radius: 28px;
  overflow: hidden;
}
.hero { gap: 8px; }
.form { gap: 14px; }
.error { color: var(--danger-text); font-size: 14px; font-weight: 600; }
.or { display: flex; align-items: center; gap: 10px; color: var(--text-muted); font-size: 13px; }
.or::before, .or::after { content: ''; flex: 1; height: 2px; border-radius: 1px; background: var(--border); }
.account { display: block; width: 100%; padding: 0; border: 0; background: none; text-align: left; }
.account:disabled { opacity: 0.6; }
.note { gap: 8px; align-items: flex-start; }
.note svg { flex: none; margin-top: 2px; }
</style>
