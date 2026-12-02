// Phone sounds made with Web Audio (no audio files): UK ringtone, the line connecting, a quiet
// background where the caller is (room tone at home, passing cars outside), line hiss, and the
// end-of-call beeps.

type Scene = 'home' | 'street'

export class CallSound {
  private ctx: AudioContext | null
  private master: GainNode | null = null
  private bed: AudioNode[] = []
  private timers: ReturnType<typeof setTimeout>[] = []
  private ring: ReturnType<typeof setInterval> | undefined
  private volume = 1

  constructor() {
    const Ctx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext
    this.ctx = Ctx ? new Ctx() : null
  }

  /** Call on a tap so the browser lets sound play later. */
  unlock() {
    this.ctx?.resume()
  }

  private noise(kind: 'white' | 'brown', seconds = 3) {
    const ctx = this.ctx!
    const buf = ctx.createBuffer(1, ctx.sampleRate * seconds, ctx.sampleRate)
    const d = buf.getChannelData(0)
    let last = 0
    for (let i = 0; i < d.length; i++) {
      const w = Math.random() * 2 - 1
      if (kind === 'white') d[i] = w
      else {
        last = (last + 0.02 * w) / 1.02
        d[i] = last * 3.5
      }
    }
    const src = ctx.createBufferSource()
    src.buffer = buf
    src.loop = true
    return src
  }

  // ------------------------------------------------------------------ ringing
  private ringOnce() {
    const ctx = this.ctx
    if (!ctx) return
    const now = ctx.currentTime
    for (const start of [0, 0.6]) {
      const g = ctx.createGain()
      g.gain.setValueAtTime(0, now + start)
      g.gain.linearRampToValueAtTime(0.18, now + start + 0.02)
      g.gain.setValueAtTime(0.18, now + start + 0.38)
      g.gain.linearRampToValueAtTime(0, now + start + 0.4)
      g.connect(ctx.destination)
      for (const f of [400, 450]) {
        const o = ctx.createOscillator()
        o.frequency.value = f
        o.connect(g)
        o.start(now + start)
        o.stop(now + start + 0.42)
      }
    }
    if (navigator.vibrate) navigator.vibrate([400, 200, 400])
  }

  startRinging() {
    this.unlock()
    this.ringOnce()
    this.ring = setInterval(() => this.ringOnce(), 3000)
  }

  stopRinging() {
    clearInterval(this.ring)
    if (navigator.vibrate) navigator.vibrate(0)
  }

  // ------------------------------------------------------------------ the line
  /** Picked up: a click, then the caller's surroundings fade in through a phone-band filter. */
  connect(scene: Scene) {
    const ctx = this.ctx
    if (!ctx) return
    this.unlock()
    const now = ctx.currentTime
    // Phone band: 300–3400 Hz.
    const hp = ctx.createBiquadFilter()
    hp.type = 'highpass'
    hp.frequency.value = 300
    const lp = ctx.createBiquadFilter()
    lp.type = 'lowpass'
    lp.frequency.value = 3400
    hp.connect(lp).connect(ctx.destination)
    this.master = ctx.createGain()
    this.master.gain.setValueAtTime(0, now)
    this.master.gain.linearRampToValueAtTime(this.volume, now + 0.6)
    this.master.connect(hp)

    // Click of the line opening.
    const click = ctx.createBufferSource()
    click.buffer = ctx.createBuffer(1, ctx.sampleRate * 0.03, ctx.sampleRate)
    click.buffer.getChannelData(0).forEach((_, i, a) => (a[i] = (Math.random() * 2 - 1) * (1 - i / a.length)))
    const cg = ctx.createGain()
    cg.gain.value = 0.25
    click.connect(cg).connect(ctx.destination)
    click.start(now)

    // Line hiss, gently wavering.
    const hiss = this.noise('white')
    const hg = ctx.createGain()
    hg.gain.value = 0.006
    const lfo = ctx.createOscillator()
    lfo.frequency.value = 0.15
    const lfoGain = ctx.createGain()
    lfoGain.gain.value = 0.003
    lfo.connect(lfoGain).connect(hg.gain)
    hiss.connect(hg).connect(this.master)
    hiss.start()
    lfo.start()
    this.bed.push(hiss, lfo)

    // Room tone at home / traffic rumble outside.
    const room = this.noise('brown', 4)
    const rf = ctx.createBiquadFilter()
    rf.type = 'lowpass'
    rf.frequency.value = scene === 'home' ? 380 : 650
    const rg = ctx.createGain()
    rg.gain.value = scene === 'home' ? 0.05 : 0.09
    room.connect(rf).connect(rg).connect(this.master)
    room.start()
    this.bed.push(room)

    if (scene === 'street') this.every(6, 14, () => this.carPasses())
    else this.every(12, 26, () => this.clink())
  }

  private every(minS: number, maxS: number, fn: () => void) {
    const tick = () => {
      fn()
      this.timers.push(setTimeout(tick, (minS + Math.random() * (maxS - minS)) * 1000))
    }
    this.timers.push(setTimeout(tick, (2 + Math.random() * minS) * 1000))
  }

  /** A car driving past the caller. */
  private carPasses() {
    const ctx = this.ctx
    if (!ctx || !this.master) return
    const now = ctx.currentTime
    const dur = 3 + Math.random() * 2
    const src = this.noise('brown', 2)
    const f = ctx.createBiquadFilter()
    f.type = 'bandpass'
    f.Q.value = 0.8
    f.frequency.setValueAtTime(320, now)
    f.frequency.linearRampToValueAtTime(900, now + dur * 0.5)
    f.frequency.linearRampToValueAtTime(280, now + dur)
    const g = ctx.createGain()
    g.gain.setValueAtTime(0, now)
    g.gain.linearRampToValueAtTime(0.32 + Math.random() * 0.2, now + dur * 0.5)
    g.gain.linearRampToValueAtTime(0, now + dur)
    src.connect(f).connect(g).connect(this.master)
    src.start(now)
    src.stop(now + dur + 0.1)
  }

  /** A cup or spoon somewhere in the caller's kitchen. */
  private clink() {
    const ctx = this.ctx
    if (!ctx || !this.master) return
    const now = ctx.currentTime
    for (const [i, f] of [2300 + Math.random() * 900, 3100 + Math.random() * 600].entries()) {
      const o = ctx.createOscillator()
      o.frequency.value = f
      const g = ctx.createGain()
      const t = now + i * 0.09
      g.gain.setValueAtTime(0.03, t)
      g.gain.exponentialRampToValueAtTime(0.0005, t + 0.25)
      o.connect(g).connect(this.master)
      o.start(t)
      o.stop(t + 0.3)
    }
  }

  // ------------------------------------------------------------------ recorded voice
  private clips = new Map<string, Promise<AudioBuffer | null>>()
  private voiceOut: AudioNode | null = null
  private playing: AudioBufferSourceNode | null = null

  /** Fetch + decode a recorded line ahead of time (null if it is missing). */
  load(url: string): Promise<AudioBuffer | null> {
    const ctx = this.ctx
    if (!ctx) return Promise.resolve(null)
    let p = this.clips.get(url)
    if (!p) {
      p = fetch(url)
        .then((r) => (r.ok ? r.arrayBuffer() : Promise.reject(new Error(String(r.status)))))
        .then((b) => ctx.decodeAudioData(b))
        .catch(() => null)
      this.clips.set(url, p)
    }
    return p
  }

  /** The caller's voice as heard down a phone line: a bit narrower, a bit compressed. */
  private voiceChain() {
    const ctx = this.ctx!
    if (this.voiceOut) return this.voiceOut
    const hp = ctx.createBiquadFilter()
    hp.type = 'highpass'
    hp.frequency.value = 220
    const lp = ctx.createBiquadFilter()
    lp.type = 'lowpass'
    lp.frequency.value = 4200
    const comp = ctx.createDynamicsCompressor()
    comp.threshold.value = -20
    comp.ratio.value = 3
    hp.connect(lp).connect(comp).connect(ctx.destination)
    this.voiceOut = hp
    return hp
  }

  /** Play a recorded line; resolves when it finishes (or straight away if it can't be played). */
  async playClip(url: string): Promise<boolean> {
    const ctx = this.ctx
    const buf = await this.load(url)
    if (!ctx || !buf) return false
    this.unlock()
    const src = ctx.createBufferSource()
    src.buffer = buf
    const g = ctx.createGain()
    g.gain.value = this.volume
    src.connect(g).connect(this.voiceChain())
    this.playing = src
    await new Promise<void>((resolve) => {
      src.onended = () => resolve()
      src.start()
    })
    if (this.playing === src) this.playing = null
    return true
  }

  stopClip() {
    try {
      this.playing?.stop()
    } catch {
      /* not started */
    }
    this.playing = null
  }

  /** Speaker on/off: the background follows the same volume as the voice. */
  setVolume(v: number) {
    this.volume = v
    if (this.ctx && this.master) this.master.gain.setTargetAtTime(v, this.ctx.currentTime, 0.1)
  }

  /** The caller hung up: three short beeps. */
  async hangUpBeeps() {
    const ctx = this.ctx
    this.stopLine()
    if (!ctx) return
    const now = ctx.currentTime + 0.25
    for (let i = 0; i < 3; i++) {
      const o = ctx.createOscillator()
      o.frequency.value = 425
      const g = ctx.createGain()
      const t = now + i * 0.42
      g.gain.setValueAtTime(0, t)
      g.gain.linearRampToValueAtTime(0.12 * this.volume, t + 0.01)
      g.gain.setValueAtTime(0.12 * this.volume, t + 0.22)
      g.gain.linearRampToValueAtTime(0, t + 0.24)
      o.connect(g).connect(ctx.destination)
      o.start(t)
      o.stop(t + 0.26)
    }
    await new Promise((r) => setTimeout(r, 1600))
  }

  stopLine() {
    this.stopClip()
    this.timers.forEach(clearTimeout)
    this.timers = []
    for (const n of this.bed) {
      try {
        ;(n as AudioScheduledSourceNode).stop()
      } catch {
        /* already stopped */
      }
    }
    this.bed = []
    this.master?.disconnect()
    this.master = null
  }

  close() {
    this.stopRinging()
    this.stopLine()
    this.ctx?.close()
  }
}
