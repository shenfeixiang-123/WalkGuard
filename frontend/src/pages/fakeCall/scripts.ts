// Fake-call conversations. Each step is one thing the caller says, then a pause for "your" answer
// (with a hint of what you could say, so it is easy to play along out loud).
// NOTE: public/audio/call/ holds recordings of exactly these lines, in this order — re-record if you edit them
// (see README, 「虚拟来电」).

export type Scenario = 'walk' | 'pickup' | 'excuse'
export type Lang = 'zh' | 'en'

export interface Step {
  /** What the caller says — split into short phrases so it sounds natural (and Chrome never cuts it off). */
  say: string
  /** Seconds left for you to answer before the caller speaks again. */
  wait: number
  /** Something you could say back (shown small under the subtitle). */
  reply?: string
}

export interface Script {
  /** Where the caller is — picks the background sound. */
  scene: 'home' | 'street'
  steps: Step[]
  /** Stays on the line: after the steps, these check-ins repeat until you hang up. */
  loop?: Step[]
  /** Otherwise the caller says goodbye and hangs up after the last step. */
}

const ZH: Record<Scenario, Script> = {
  walk: {
    scene: 'home',
    steps: [
      { say: '喂？到哪儿啦？', wait: 3.5, reply: '刚出图书馆，在路上了' },
      { say: '哦好好。那你别挂啊，我陪你说说话，等你到家再挂。', wait: 2.5, reply: '好' },
      { say: '你今天怎么这么晚才回去呀？', wait: 5, reply: '作业还没写完 / 实验做得晚' },
      { say: '嗯……辛苦了。吃饭了没有？没吃的话回去煮点面，别饿着。', wait: 4, reply: '吃过了 / 回去吃' },
      { say: '你现在走到哪条路了？路上灯亮不亮？', wait: 5, reply: '在 ×× 路，挺亮的' },
      { say: '那还行。你走大路啊，别抄那个小道，黑乎乎的。', wait: 3, reply: '知道啦' },
      { say: '对了，你室友在家吗？', wait: 4, reply: '在的' },
      { say: '好。我这边刚把衣服收了，外面风好大，你冷不冷？', wait: 4, reply: '还好' },
      { say: '还有多远？大概几分钟？', wait: 4, reply: '五分钟左右' },
      { say: '嗯，那快了。我在呢，你慢慢走。', wait: 6 },
    ],
    loop: [
      { say: '还在吗？我听着呢。', wait: 7, reply: '在的' },
      { say: '走到哪儿了？', wait: 7, reply: '快到了' },
      { say: '嗯嗯，没事，我就在这儿，不急。', wait: 8 },
      { say: '前面过马路看着点车啊。', wait: 7, reply: '好' },
      { say: '到楼下了跟我说一声，我再挂。', wait: 8, reply: '好的' },
      { say: '嗯？刚刚信号不太好，你说什么？', wait: 6 },
    ],
  },
  pickup: {
    scene: 'street',
    steps: [
      { say: '喂，你出来了没？', wait: 3, reply: '出来了' },
      { say: '我已经在路上了，过来接你，大概两分钟就到。', wait: 3, reply: '好' },
      { say: '你现在在哪个位置？给我说个路口。', wait: 5, reply: '在 ×× 路口' },
      { say: '行，我知道那儿。你就站在亮一点的地方等我，别往暗的地方走。', wait: 3, reply: '嗯' },
      { say: '我这边前面红灯……好，绿了。', wait: 3 },
      { say: '你看到一辆白色的车没？我开着双闪。', wait: 4, reply: '还没看到' },
      { say: '那再等我一下，拐个弯就到了。', wait: 4 },
      { say: '看到你了看到你了，你往前走两步，我就停在路边。', wait: 3, reply: '看到了' },
      { say: '好，上车吧，我先挂了啊。', wait: 0 },
    ],
  },
  excuse: {
    scene: 'street',
    steps: [
      { say: '喂？你在哪儿呢？', wait: 3, reply: '在外面，怎么了？' },
      { say: '完了，我钥匙落屋里了，现在被锁在外面进不去。', wait: 4, reply: '啊？' },
      { say: '你钥匙带着没？能不能现在回来一趟？', wait: 4, reply: '带了，我马上回' },
      { say: '外面好冷啊，我手机也只剩百分之十的电了。', wait: 3, reply: '你等我一下' },
      { say: '你大概多久能到？', wait: 4, reply: '十分钟' },
      { say: '行，那你快点啊，我在楼下门口等你。', wait: 3, reply: '好' },
      { say: '到了给我打电话，我先挂了，省点电。', wait: 0 },
    ],
  },
}

const EN: Record<Scenario, Script> = {
  walk: {
    scene: 'home',
    steps: [
      { say: 'Hiya! Where are you now?', wait: 3.5, reply: 'Just left campus' },
      { say: "Oh good. Stay on the phone, yeah? I'll keep you company till you're in.", wait: 2.5, reply: 'Okay' },
      { say: "How come you're so late tonight?", wait: 5, reply: 'Library / the lab ran late' },
      { say: 'Ah, bless you. Have you eaten? Make yourself something proper when you get in.', wait: 4, reply: "I'll have something at home" },
      { say: 'Which road are you on now? Is it well lit?', wait: 5, reply: "I'm on … road, it's fine" },
      { say: "Okay. Stick to the main road, don't cut through the back way. It's so dark.", wait: 3, reply: 'I know' },
      { say: 'Is anyone home at yours?', wait: 4, reply: 'Yeah, my flatmate' },
      { say: "Right. I've just put the kettle on. It's freezing tonight, isn't it?", wait: 4, reply: 'So cold' },
      { say: 'How far is it now? Five minutes?', wait: 4, reply: 'About five' },
      { say: "Not long then. I'm here, take your time.", wait: 6 },
    ],
    loop: [
      { say: "You still there? I'm listening.", wait: 7, reply: "Yeah, I'm here" },
      { say: 'Where are you now?', wait: 7, reply: 'Nearly there' },
      { say: "Mm-hm. No rush, I'm not going anywhere.", wait: 8 },
      { say: 'Careful crossing at the junction.', wait: 7, reply: 'Will do' },
      { say: "Tell me when you're at the door, then I'll let you go.", wait: 8, reply: 'Okay' },
      { say: 'Sorry, you broke up a bit there. What did you say?', wait: 6 },
    ],
  },
  pickup: {
    scene: 'street',
    steps: [
      { say: 'Hey, you out yet?', wait: 3, reply: 'Yeah, just now' },
      { say: "I'm on my way to get you. Be there in about two minutes.", wait: 3, reply: 'Great' },
      { say: 'Where are you exactly? Which corner?', wait: 5, reply: 'By the … junction' },
      { say: "Okay, I know it. Wait somewhere nice and bright, yeah? Don't wander off.", wait: 3, reply: 'Okay' },
      { say: 'Just at the lights now… right, green.', wait: 3 },
      { say: "Can you see a white car? I've got my hazards on.", wait: 4, reply: 'Not yet' },
      { say: "Hang on, I'm just coming round the corner.", wait: 4 },
      { say: "I can see you! Walk up a bit, I'm pulled in on the left.", wait: 3, reply: 'Got you' },
      { say: 'Great, jump in. See you in a sec.', wait: 0 },
    ],
  },
  excuse: {
    scene: 'street',
    steps: [
      { say: 'Hey, where are you?', wait: 3, reply: "I'm out, what's up?" },
      { say: "Ugh, I've locked myself out. My keys are inside.", wait: 4, reply: 'Oh no' },
      { say: "Have you got yours on you? Could you come back now?", wait: 4, reply: "Yeah, I'll come now" },
      { say: "It's freezing out here, and my phone's on ten percent.", wait: 3, reply: 'Hang on' },
      { say: 'How long will you be?', wait: 4, reply: 'Ten minutes' },
      { say: "Okay, please hurry. I'll wait by the front door.", wait: 3, reply: 'Okay' },
      { say: "Call me when you're close. I'm hanging up to save battery.", wait: 0 },
    ],
  },
}

export function scriptFor(scenario: Scenario, lang: Lang): Script {
  return (lang === 'zh' ? ZH : EN)[scenario]
}

/** Split a line into short phrases (at sentence ends and longer commas). */
export function phrases(text: string): string[] {
  const parts = text.match(/[^。！？!?…]+[。！？!?…]*/g) ?? [text]
  return parts.map((p) => p.trim()).filter(Boolean)
}

/** Guess whether the caller would have a woman's or a man's voice. */
export function guessGender(name: string, relation?: string | null): 'f' | 'm' {
  const s = `${relation ?? ''} ${name}`.toLowerCase()
  if (/(dad|father|brother|grandpa|uncle|boyfriend|husband|son\b|爸|父|哥|弟|爷|叔|舅|男友|老公)/.test(s)) return 'm'
  return 'f'
}

// ---------------------------------------------------------------- recorded voices
/** public/audio/call/manifest.json — which conversations have recordings, and of whose voice. */
export interface Recordings {
  /** e.g. "zh-f-walk" → { steps: 10, loop: 6 } */
  sets: Record<string, { steps: number; loop?: number }>
  /** e.g. "zh-f" → "ElevenLabs · Xiaoyu" (shown in settings) */
  voices?: Record<string, string>
}

export const recordingKey = (lang: Lang, gender: 'f' | 'm', scenario: Scenario) => `${lang}-${gender}-${scenario}`

/** URL of one recorded line: steps are s01…, stay-on-the-line check-ins l01… */
export function clipUrl(key: string, part: 's' | 'l', index: number) {
  return `/audio/call/${key}-${part}${String(index + 1).padStart(2, '0')}.mp3`
}

let manifest: Promise<Recordings | null> | null = null
export function loadRecordings(): Promise<Recordings | null> {
  manifest ??= fetch('/audio/call/manifest.json')
    .then((r) => (r.ok ? (r.json() as Promise<Recordings>) : null))
    .catch(() => null)
  return manifest
}
