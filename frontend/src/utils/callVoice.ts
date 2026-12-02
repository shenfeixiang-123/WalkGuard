// Picks the most natural speech voice the browser has (Chrome's online Google voices first, then the
// best local ones) and speaks one phrase at a time, with a watchdog because `onend` is not reliable.

type Gender = 'f' | 'm'
type Lang = 'zh' | 'en'

// Name fragments in order of preference. Chrome on Mac/Windows, Edge, and Safari voices are covered.
const PREFS: Record<Lang, Record<Gender, string[]>> = {
  en: {
    f: ['Google UK English Female', 'Microsoft Sonia', 'Microsoft Libby', 'Serena', 'Kate', 'Stephanie', 'Martha', 'Microsoft Hazel', 'Flo', 'Shelley', 'Sandy', 'Moira', 'Samantha', 'Karen', 'Google US English'],
    m: ['Google UK English Male', 'Microsoft Ryan', 'Microsoft Thomas', 'Daniel', 'Arthur', 'Oliver', 'Microsoft George', 'Reed', 'Eddy', 'Rocko', 'Rishi', 'Alex'],
  },
  zh: {
    f: ['Google 普通话', 'Microsoft Xiaoxiao', 'Microsoft Xiaoyi', 'Tingting', '婷婷', 'Lili', 'Microsoft Huihui', 'Flo', 'Shelley', 'Sandy', 'Google 國語', '美嘉'],
    m: ['Microsoft Yunxi', 'Microsoft Yunjian', 'Microsoft Kangkang', 'Reed', 'Eddy', 'Rocko', 'Han', 'Li-mu'],
  },
}
const NOVELTY = /Albert|Bad News|Bahh|Bells|Boing|Bubbles|Cellos|Fred|Good News|Jester|Junior|Organ|Ralph|Whisper|Zarvox|Trinoids|Superstar|Wobble|Grandma|Grandpa/

let failedNet = false // an online voice failed once (offline?) → stick to local ones

function voices() {
  return 'speechSynthesis' in window ? window.speechSynthesis.getVoices() : []
}

export function waitForVoices(): Promise<void> {
  if (!('speechSynthesis' in window) || voices().length) return Promise.resolve()
  return new Promise((resolve) => {
    const done = () => resolve()
    window.speechSynthesis.addEventListener('voiceschanged', done, { once: true })
    setTimeout(done, 1500)
  })
}

export function pickVoice(lang: Lang, gender: Gender): { voice: SpeechSynthesisVoice | null; pitch: number } {
  const all = voices().filter((v) => v.lang.toLowerCase().startsWith(lang) && !NOVELTY.test(v.name) && !(failedNet && !v.localService))
  const mainland = (v: SpeechSynthesisVoice) => (lang === 'zh' ? /CN|cmn|Hans/i.test(v.lang) : /GB|UK/i.test(v.lang))
  const rank = (g: Gender) => {
    for (const frag of PREFS[lang][g]) {
      const hits = all.filter((v) => v.name.includes(frag))
      const best = hits.find(mainland) ?? hits[0]
      if (best) return best
    }
    return null
  }
  const own = rank(gender)
  if (own) return { voice: own, pitch: 1 }
  // No voice of that kind: borrow the other one and shift the pitch a little.
  const other = rank(gender === 'f' ? 'm' : 'f') ?? all.find(mainland) ?? all[0] ?? null
  return { voice: other, pitch: gender === 'm' ? 0.82 : 1.15 }
}

export interface SpeakOpts {
  lang: Lang
  gender: Gender
  volume: number
  /** Return false to stop (call ended). */
  alive: () => boolean
}

const jitter = (a: number, b: number) => a + Math.random() * (b - a)

/** Speak one phrase; resolves when it has been said (or a sensible time has passed). */
function speakPhrase(text: string, o: SpeakOpts, rate: number): Promise<void> {
  return new Promise((resolve) => {
    if (!o.alive()) return resolve()
    const { voice, pitch } = pickVoice(o.lang, o.gender)
    const u = new SpeechSynthesisUtterance(text)
    if (voice) u.voice = voice
    u.lang = voice?.lang ?? (o.lang === 'zh' ? 'zh-CN' : 'en-GB')
    u.rate = rate
    u.pitch = pitch * jitter(0.97, 1.04)
    u.volume = o.volume
    let finished = false
    const finish = () => {
      if (finished) return
      finished = true
      clearTimeout(watchdog)
      resolve()
    }
    // Chrome sometimes never fires `onend` (especially online voices): move on after a fair estimate.
    const estimate = ((o.lang === 'zh' ? 0.27 : 0.075) * text.length) / rate
    const watchdog = setTimeout(finish, (estimate + 2.5) * 1000)
    u.onend = finish
    u.onerror = (e) => {
      if (voice && !voice.localService && e.error !== 'interrupted' && e.error !== 'canceled') failedNet = true
      finish()
    }
    window.speechSynthesis.speak(u)
  })
}

/** Speak a caller line phrase by phrase with small natural gaps. */
export async function speakLine(parts: string[], o: SpeakOpts) {
  if (!('speechSynthesis' in window)) return
  const rate = o.lang === 'zh' ? jitter(1.0, 1.1) : jitter(0.98, 1.06)
  for (const [i, p] of parts.entries()) {
    if (!o.alive()) return
    if (i > 0) await new Promise((r) => setTimeout(r, jitter(140, 340)))
    await speakPhrase(p, o, rate)
  }
}

export function stopSpeaking() {
  if ('speechSynthesis' in window) window.speechSynthesis.cancel()
}

export function voiceLabel(lang: Lang, gender: Gender) {
  const v = pickVoice(lang, gender).voice
  return v ? v.name.replace(/\s*\(.*\)$/, '') : ''
}
