<script setup lang="ts">
// Virtual companion: a scheduled, realistic incoming call. The caller talks through one of three
// conversations in a natural voice, leaving pauses for you to answer, with phone-line sounds behind.
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { Grid3x3, Mic, MicOff, Phone, PhoneOff, Volume2 } from 'lucide-vue-next'
import { api, type Contact } from '@/api'
import PageHeader from '@/components/PageHeader.vue'
import SegmentedControl from '@/components/SegmentedControl.vue'
import SwButton from '@/components/SwButton.vue'
import SwCard from '@/components/SwCard.vue'
import SwToggle from '@/components/SwToggle.vue'
import UserAvatar from '@/components/UserAvatar.vue'
import { useAppStore } from '@/stores/app'
import { CallSound } from '@/utils/callAudio'
import { speakLine, stopSpeaking, voiceLabel, waitForVoices } from '@/utils/callVoice'
import { clipUrl, guessGender, loadRecordings, phrases, recordingKey, scriptFor, type Recordings, type Scenario, type Step } from './fakeCall/scripts'

type Stage = 'setup' | 'waiting' | 'ringing' | 'incall' | 'ended'

const { t } = useI18n()
const app = useAppStore()

const stage = ref<Stage>('setup')
const contacts = ref<Contact[]>([])
const callerChoice = ref<string>('custom')
const customName = ref(t('fakeCall.defaultName'))
const delay = ref<'0' | '10' | '30' | '60'>('10')
const scenario = ref<Scenario>('walk')
const voice = ref(true)
const gender = ref<'f' | 'm'>('f')
const voicesReady = ref(0)
const recordings = ref<Recordings | null>(null)

const secondsLeft = ref(0)
const elapsed = ref(0)
const subtitle = ref('')
const replyHint = ref('')
const callerHungUp = ref(false)
const muted = ref(false)
const speaker = ref(true)
const keypad = ref(false)

const lang = computed(() => (app.locale === 'zh' ? 'zh' : 'en') as 'zh' | 'en')
const callerName = computed(() => {
  const c = contacts.value.find((x) => String(x.id) === callerChoice.value)
  return c ? c.name : customName.value.trim() || t('fakeCall.custom')
})
const callerContact = computed(() => contacts.value.find((x) => String(x.id) === callerChoice.value))
const callerColor = computed(() => callerContact.value?.avatar_color ?? '#7C66D9')
const recKey = computed(() => recordingKey(lang.value, gender.value, scenario.value))
const recorded = computed(() => recordings.value?.sets[recKey.value])
const voiceName = computed(() =>
  recorded.value
    ? (recordings.value?.voices?.[`${lang.value}-${gender.value}`] ?? t('fakeCall.recorded'))
    : (voicesReady.value, voiceLabel(lang.value, gender.value)),
)
const clock = computed(() => {
  const m = Math.floor(elapsed.value / 60)
  const s = elapsed.value % 60
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
})

// A mum sounds like a mum: guess the voice from the caller (can still be changed).
watch([callerName, callerContact], () => (gender.value = guessGender(callerName.value, callerContact.value?.relation)), { immediate: true })

// ---------------------------------------------------------------- timers & audio
let countdown: ReturnType<typeof setInterval> | undefined
let callClock: ReturnType<typeof setInterval> | undefined
let sound: CallSound | null = null
let callId = 0 // bumps on hang-up so a running conversation stops

const sleep = (s: number) => new Promise((r) => setTimeout(r, s * 1000))
const volume = () => (speaker.value ? 1 : 0.3)
watch(speaker, () => sound?.setVolume(volume()))

/** `clip` is the recorded version of this line, when there is one. */
async function say(step: Step, alive: () => boolean, clip?: string) {
  replyHint.value = ''
  subtitle.value = step.say
  const played = voice.value && clip && sound ? await sound.playClip(clip) : false
  if (played || !alive()) {
    /* the recording said it */
  } else if (voice.value) await speakLine(phrases(step.say), { lang: lang.value, gender: gender.value, volume: volume(), alive })
  else await sleep(Math.max(2, step.say.length * (lang.value === 'zh' ? 0.22 : 0.06)))
  if (!alive()) return
  replyHint.value = step.reply ?? ''
  // Your turn to answer (a little longer when the caller isn't speaking aloud).
  await sleep(step.wait + Math.random() * 1.2 + (voice.value ? 0 : 1.5))
}

async function converse() {
  const id = callId
  const alive = () => id === callId && stage.value === 'incall'
  const script = scriptFor(scenario.value, lang.value)
  const rec = voice.value ? recorded.value : undefined
  const key = recKey.value
  const stepClip = (i: number) => (rec && i < rec.steps ? clipUrl(key, 's', i) : undefined)
  const loopClip = (i: number) => (rec?.loop && i < rec.loop ? clipUrl(key, 'l', i) : undefined)
  // Start loading the recordings straight away so there are no gaps.
  script.steps.forEach((_, i) => stepClip(i) && sound?.load(stepClip(i)!))
  script.loop?.forEach((_, i) => loopClip(i) && sound?.load(loopClip(i)!))
  sound?.connect(script.scene)
  sound?.setVolume(volume())
  await sleep(0.9)
  for (const [i, step] of script.steps.entries()) {
    if (!alive()) return
    await say(step, alive, stepClip(i))
  }
  if (script.loop) {
    // Stays on the line until you hang up.
    for (let i = 0; alive(); i++) await say(script.loop[i % script.loop.length], alive, loopClip(i % script.loop.length))
    return
  }
  if (!alive()) return
  callerHungUp.value = true
  replyHint.value = ''
  await sound?.hangUpBeeps()
  if (alive()) finish()
}

// ---------------------------------------------------------------- actions
function schedule() {
  // Created on this tap so the browser allows sound later.
  sound = sound ?? new CallSound()
  sound.unlock()
  const wait = Number(delay.value)
  if (wait === 0) {
    startRinging()
    return
  }
  stage.value = 'waiting'
  secondsLeft.value = wait
  countdown = setInterval(() => {
    secondsLeft.value -= 1
    if (secondsLeft.value <= 0) {
      clearInterval(countdown)
      startRinging()
    }
  }, 1000)
}

function startRinging() {
  stage.value = 'ringing'
  sound?.startRinging()
}

function cancelWaiting() {
  clearInterval(countdown)
  stage.value = 'setup'
}

function accept() {
  sound?.stopRinging()
  stage.value = 'incall'
  elapsed.value = 0
  subtitle.value = ''
  replyHint.value = ''
  callerHungUp.value = false
  callId += 1
  callClock = setInterval(() => (elapsed.value += 1), 1000)
  converse()
}

function finish() {
  callId += 1
  sound?.stopRinging()
  sound?.stopLine()
  clearInterval(callClock)
  stopSpeaking()
  stage.value = 'ended'
  setTimeout(() => {
    if (stage.value === 'ended') stage.value = 'setup'
  }, 2200)
}

function hangUp() {
  callerHungUp.value = false
  finish()
}

function toggleMute() {
  muted.value = !muted.value
}

onMounted(async () => {
  waitForVoices().then(() => (voicesReady.value += 1))
  loadRecordings().then((r) => (recordings.value = r))
  contacts.value = await api.contacts().catch(() => [])
  const primary = contacts.value.find((c) => c.is_primary) ?? contacts.value[0]
  if (primary) callerChoice.value = String(primary.id)
})

onBeforeUnmount(() => {
  callId += 1
  clearInterval(countdown)
  clearInterval(callClock)
  stopSpeaking()
  sound?.close()
})
</script>

<template>
  <main class="page">
    <PageHeader :title="$t('fakeCall.title')" />

    <template v-if="stage === 'setup' || stage === 'ended'">
      <p class="text-muted">{{ $t('fakeCall.intro') }}</p>
      <p v-if="stage === 'ended'" class="ended" role="status">
        {{ $t(callerHungUp ? 'fakeCall.endedByCaller' : 'fakeCall.ended', { t: clock }) }}
      </p>

      <p class="section-label">{{ $t('fakeCall.caller') }}</p>
      <SwCard>
        <div class="callers" role="radiogroup" :aria-label="$t('fakeCall.caller')">
          <button
            v-for="c in contacts"
            :key="c.id"
            type="button"
            role="radio"
            class="caller"
            :class="{ 'caller--on': callerChoice === String(c.id) }"
            :aria-checked="callerChoice === String(c.id)"
            @click="callerChoice = String(c.id)"
          >
            <UserAvatar :initial="c.initial" :color="c.avatar_color" :avatar="c.avatar" :size="44" />
            <span>{{ c.name }}</span>
          </button>
          <button
            type="button"
            role="radio"
            class="caller"
            :class="{ 'caller--on': callerChoice === 'custom' }"
            :aria-checked="callerChoice === 'custom'"
            @click="callerChoice = 'custom'"
          >
            <UserAvatar initial="+" color="#7C66D9" :size="44" />
            <span>{{ $t('fakeCall.custom') }}</span>
          </button>
        </div>
        <input
          v-if="callerChoice === 'custom'"
          v-model="customName"
          class="field"
          :aria-label="$t('fakeCall.customName')"
          :placeholder="$t('fakeCall.customName')"
          maxlength="30"
        />
      </SwCard>

      <p class="section-label">{{ $t('fakeCall.when') }}</p>
      <SegmentedControl
        v-model="delay"
        :label="$t('fakeCall.when')"
        :options="[
          { value: '0', label: $t('fakeCall.now') },
          { value: '10', label: '10 s' },
          { value: '30', label: '30 s' },
          { value: '60', label: '1 min' },
        ]"
      />

      <p class="section-label">{{ $t('fakeCall.topic') }}</p>
      <SegmentedControl
        v-model="scenario"
        :label="$t('fakeCall.topic')"
        :options="[
          { value: 'walk', label: $t('fakeCall.topics.walk') },
          { value: 'pickup', label: $t('fakeCall.topics.pickup') },
          { value: 'excuse', label: $t('fakeCall.topics.excuse') },
        ]"
      />
      <p class="text-sm text-muted topic-sub">{{ $t(`fakeCall.topicSub.${scenario}`) }}</p>

      <SwCard>
        <div class="row row--between">
          <div class="stack">
            <span class="title-md">{{ $t('fakeCall.voice') }}</span>
            <span class="text-xs text-muted">{{ $t('fakeCall.voiceSub') }}</span>
          </div>
          <SwToggle v-model="voice" :label="$t('fakeCall.voice')" />
        </div>
        <template v-if="voice">
          <SegmentedControl
            v-model="gender"
            :label="$t('fakeCall.voiceKind')"
            :options="[
              { value: 'f', label: $t('fakeCall.female') },
              { value: 'm', label: $t('fakeCall.male') },
            ]"
          />
          <span v-if="recorded" class="text-xs text-muted">{{ $t('fakeCall.usingRecording', { v: voiceName }) }}</span>
          <span v-else-if="voiceName" class="text-xs text-muted">{{ $t('fakeCall.usingVoice', { v: voiceName }) }}</span>
        </template>
      </SwCard>

      <SwButton :icon="Phone" @click="schedule">{{ $t('fakeCall.schedule') }}</SwButton>
    </template>

    <SwCard v-else-if="stage === 'waiting'" class="waiting">
      <span class="waiting__num" role="timer">{{ secondsLeft }}</span>
      <p class="title-md">{{ $t('fakeCall.ringIn', { s: secondsLeft }) }}</p>
      <p class="text-sm text-muted center">{{ $t('fakeCall.keepWalking') }}</p>
      <SwButton variant="secondary" @click="cancelWaiting">{{ $t('fakeCall.cancel') }}</SwButton>
    </SwCard>

    <!-- Full-screen phone call UI (teleported so it always covers the whole phone) -->
    <Teleport defer to="#overlay-root">
    <div v-if="stage === 'ringing' || stage === 'incall'" class="call" role="dialog" aria-modal="true" :aria-label="callerName">
      <div class="call__top">
        <UserAvatar :initial="callerName.slice(0, 1).toUpperCase()" :color="callerColor" :avatar="callerContact?.avatar" :size="96" />
        <h1 class="call__name">{{ callerName }}</h1>
        <p class="call__sub">{{ stage === 'incall' ? clock : $t('fakeCall.mobile') }}</p>
      </div>

      <div v-if="stage === 'incall'" class="call__talk">
        <p v-if="subtitle" class="call__line" aria-live="polite">{{ subtitle }}</p>
        <p v-if="callerHungUp" class="call__hint">{{ $t('fakeCall.callerHungUp') }}</p>
        <p v-else-if="replyHint" class="call__hint">{{ $t('fakeCall.youCanSay', { s: replyHint }) }}</p>
      </div>

      <div v-if="stage === 'ringing'" class="call__answer">
        <button type="button" class="round round--decline" :aria-label="$t('fakeCall.decline')" @click="hangUp">
          <PhoneOff :size="30" aria-hidden="true" />
        </button>
        <button type="button" class="round round--accept" :aria-label="$t('fakeCall.accept')" @click="accept">
          <Phone :size="30" aria-hidden="true" />
        </button>
      </div>

      <div v-else class="call__controls">
        <div class="call__grid">
          <button type="button" class="ctl" :class="{ 'ctl--on': muted }" :aria-pressed="muted" @click="toggleMute">
            <span class="ctl__icon"><MicOff v-if="muted" :size="26" /><Mic v-else :size="26" /></span>
            <span>{{ $t('fakeCall.mute') }}</span>
          </button>
          <button type="button" class="ctl" :class="{ 'ctl--on': keypad }" :aria-pressed="keypad" @click="keypad = !keypad">
            <span class="ctl__icon"><Grid3x3 :size="26" /></span>
            <span>{{ $t('fakeCall.keypad') }}</span>
          </button>
          <button type="button" class="ctl" :class="{ 'ctl--on': speaker }" :aria-pressed="speaker" @click="speaker = !speaker">
            <span class="ctl__icon"><Volume2 :size="26" /></span>
            <span>{{ $t('fakeCall.speaker') }}</span>
          </button>
        </div>
        <button type="button" class="round round--decline" :aria-label="$t('fakeCall.end')" @click="hangUp">
          <PhoneOff :size="30" aria-hidden="true" />
        </button>
      </div>
    </div>
    </Teleport>
  </main>
</template>

<style scoped>
.ended { color: var(--success-text); font-weight: 600; }
.callers { display: flex; flex-wrap: wrap; gap: 12px; }
.caller {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  min-width: 76px;
  padding: 10px 8px;
  border-radius: 18px;
  border: 2.5px solid transparent;
  background: var(--surface-2);
  color: var(--text);
  font-size: 13px;
  font-weight: 700;
}
.caller--on { border-color: var(--primary); background: color-mix(in srgb, var(--primary) 14%, var(--surface)); }
.field {
  min-height: 46px;
  padding: 0 14px;
  border-radius: 16px;
  border: 2px solid var(--border);
  background: var(--surface);
  font-size: 16px;
  outline: none;
}
.field:focus { border-color: var(--primary-text); }
.waiting { align-items: center; padding: 28px 20px; }
.waiting__num { font-size: 64px; font-weight: 800; line-height: 1; color: var(--primary-text); }

/* ---- call screen (covers the whole phone) */
.call {
  position: absolute;
  inset: 0;
  z-index: 60;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  padding: 72px 28px 56px;
  background: #1f2340;
  color: #fff;
}
.call__top { display: flex; flex-direction: column; align-items: center; gap: 10px; }
.call__name { font-size: 32px; font-weight: 600; margin-top: 10px; }
.call__sub { font-size: 17px; opacity: 0.75; font-variant-numeric: tabular-nums; }
.topic-sub { margin-top: -6px; }
.call__talk { display: flex; flex-direction: column; align-items: center; gap: 10px; min-height: 120px; }
.call__hint { max-width: 300px; font-size: 13px; text-align: center; opacity: 0.6; }
.call__line {
  margin: 0 auto;
  max-width: 300px;
  padding: 12px 16px;
  border-radius: 16px;
  background: rgba(255, 255, 255, 0.08);
  font-size: 16px;
  line-height: 1.4;
  text-align: center;
}
.call__answer { display: flex; justify-content: space-around; }
.call__controls { display: flex; flex-direction: column; align-items: center; gap: 36px; }
.call__grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 22px; width: 100%; }
.ctl { display: flex; flex-direction: column; align-items: center; gap: 8px; border: 0; background: none; color: #fff; font-size: 13px; }
.ctl__icon { width: 68px; height: 68px; border-radius: 50%; display: grid; place-items: center; background: rgba(255, 255, 255, 0.14); }
.ctl--on .ctl__icon { background: #fff; color: #1f2340; }
.round { width: 76px; height: 76px; border-radius: 50%; border: 0; display: grid; place-items: center; color: #fff; }
.round--decline { background: #e5533f; }
.round--accept { background: #2f9e6a; animation: bob 1.2s ease-in-out infinite; }
@keyframes bob { 50% { transform: translateY(-6px); } }
@media (prefers-reduced-motion: reduce) { .round--accept { animation: none; } }
</style>
