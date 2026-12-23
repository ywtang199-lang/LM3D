import type { Vec3Tuple } from "../../../world/coords";

// Twin Gull-Wing Rostrum PA speaker towers from docs/V3_ANCHOR_SURVEY.json
export const PA_TOWERS_B: readonly Vec3Tuple[] = [
  [-93.2, -23.35, 5.5],
  [-93.2, -0.65, 5.5],
];

const MAX_PA_AUDIBLE_DIST = 235.0;

function midiToHz(midi: number): number {
  return 440 * Math.pow(2, (midi - 69) / 12);
}

/**
 * Campus PA broadcast audio bus (Gull-Wing Rostrum twin towers).
 * Routes bell/chime/piano melodies through authentic outdoor horn-speaker EQ
 * (380-3100 Hz bandpass + gentle soft-clip + subtle stadium slapback echo)
 * with smooth distance attenuation outdoors and muffled attenuation indoors.
 */
export class BroadcastPaAudio {
  private ctx: AudioContext | null = null;
  private inputGain: GainNode | null = null;
  private analyser: AnalyserNode | null = null;
  private analyserBuf = new Uint8Array(64);
  private hpFilter: BiquadFilterNode | null = null;
  private lpFilter: BiquadFilterNode | null = null;
  private shaper: WaveShaperNode | null = null;
  private delay: DelayNode | null = null;
  private delayGain: GainNode | null = null;
  private outGain: GainNode | null = null;

  private readonly clipCache = new Map<string, AudioBuffer>();
  private activeClipSource: AudioBufferSourceNode | null = null;
  private activeClipToken = 0;

  private energy = 0;
  private distanceM = 0;
  private inInterior = false;
  private disposed = false;

  constructor(
    private readonly getAudioContext: () => AudioContext | null,
    private readonly isMuted: () => boolean,
  ) {}

  getEnergy(): number {
    return this.energy;
  }

  getDistanceM(): number {
    return this.distanceM;
  }

  getLoadedClipCount(): number {
    return this.clipCache.size;
  }

  stopClip(): void {
    this.activeClipToken++;
    if (this.activeClipSource) {
      try {
        this.activeClipSource.onended = null;
        this.activeClipSource.stop();
        this.activeClipSource.disconnect();
      } catch {
        // ignore
      }
      this.activeClipSource = null;
    }
  }

  /** Lazily fetch, decode and play a real MP3 announcement through the PA horn + echo bus. */
  async playVoiceClip(url: string, onEnded?: () => void): Promise<boolean> {
    if (this.disposed) return false;
    this.stopClip();
    const token = this.activeClipToken;
    const ctx = this.ensureGraph();
    if (!ctx || !this.inputGain) return false;
    if (ctx.state === "suspended" && !this.isMuted()) {
      void ctx.resume?.().catch(() => {});
    }

    let buffer = this.clipCache.get(url);
    if (!buffer) {
      try {
        const resp = await fetch(url);
        if (!resp.ok || this.disposed || token !== this.activeClipToken) return false;
        const arr = await resp.arrayBuffer();
        if (this.disposed || token !== this.activeClipToken) return false;
        buffer = await ctx.decodeAudioData(arr);
        if (this.disposed) return false;
        this.clipCache.set(url, buffer);
      } catch {
        return false;
      }
    }

    if (this.disposed || token !== this.activeClipToken || !this.inputGain) return false;

    // Gentle 2-tone campus broadcast pre-chime (G5 -> C6) right before voice announcement
    this.playNote(79, 0.58, 0.28, true);
    const startDelay = 0.34;
    const now = ctx.currentTime;

    const src = ctx.createBufferSource();
    src.buffer = buffer;
    const clipGain = ctx.createGain();
    clipGain.gain.value = 1.15;
    src.connect(clipGain);
    clipGain.connect(this.inputGain);
    src.start(now + startDelay);
    this.activeClipSource = src;
    this.energy = 0.55;

    src.onended = () => {
      if (this.activeClipSource === src) {
        this.activeClipSource = null;
      }
      try {
        clipGain.disconnect();
      } catch {
        // ignore
      }
      if (token === this.activeClipToken) {
        onEnded?.();
      }
    };
    return true;
  }

  prime(): void {
    if (this.disposed) return;
    const ctx = this.ensureGraph();
    if (ctx && ctx.state === "suspended" && !this.isMuted()) {
      void ctx.resume?.().catch(() => {});
    }
  }

  setListenerState(playerB: Vec3Tuple, inInterior: boolean): void {
    this.inInterior = inInterior;
    let minD = Infinity;
    for (const t of PA_TOWERS_B) {
      const d = Math.hypot(playerB[0] - t[0], playerB[1] - t[1]);
      if (d < minD) minD = d;
    }
    this.distanceM = Number.isFinite(minD) ? minD : 0;
    this.applySpatialMix();
  }

  playNote(midi: number, velocity = 0.78, durationSec = 0.55, isChime = false): void {
    if (this.disposed) return;
    const vel = Math.max(0.1, Math.min(1, velocity));
    this.energy = Math.min(1, Math.max(this.energy, 0.35 + vel * 0.65));

    if (this.isMuted()) return;
    if (!this.inInterior && this.distanceM >= MAX_PA_AUDIBLE_DIST) return;

    const ctx = this.ensureGraph();
    if (!ctx || !this.inputGain) return;
    if (ctx.state === "suspended") {
      void ctx.resume?.().catch(() => {});
    }

    const now = ctx.currentTime;
    const freq = midiToHz(Math.max(24, Math.min(108, Math.round(midi))));
    const dur = Math.max(0.14, Math.min(3.4, durationSec));

    const voiceGain = ctx.createGain();
    const peak = vel * (isChime ? 0.28 : 0.22);
    voiceGain.gain.setValueAtTime(0.0001, now);
    voiceGain.gain.linearRampToValueAtTime(peak, now + 0.006);
    voiceGain.gain.exponentialRampToValueAtTime(0.0001, now + dur + (isChime ? 0.55 : 0.25));
    voiceGain.connect(this.inputGain);

    // Chime uses bright tubular/glockenspiel harmonic ratios; songs use warm broadcast electric-piano blend
    const partials: Array<{ ratio: number; type: OscillatorType; gain: number }> = isChime
      ? [
          { ratio: 1.0, type: "sine", gain: 0.72 },
          { ratio: 2.0, type: "sine", gain: 0.32 },
          { ratio: 2.76, type: "sine", gain: 0.14 },
        ]
      : [
          { ratio: 1.0, type: "triangle", gain: 0.68 },
          { ratio: 2.0, type: "sine", gain: 0.26 },
          { ratio: 3.0, type: "sine", gain: 0.08 },
        ];

    const stopAt = now + dur + (isChime ? 0.6 : 0.28);
    let primary: OscillatorNode | null = null;
    for (const p of partials) {
      if (freq * p.ratio > 9000) continue;
      const osc = ctx.createOscillator();
      const pg = ctx.createGain();
      osc.type = p.type;
      osc.frequency.setValueAtTime(freq * p.ratio, now);
      pg.gain.value = p.gain;
      osc.connect(pg);
      pg.connect(voiceGain);
      osc.start(now);
      osc.stop(stopAt);
      if (!primary) primary = osc;
    }

    if (primary) {
      primary.onended = () => {
        try {
          voiceGain.disconnect();
        } catch {
          // ignore
        }
      };
    }
  }

  update(dt: number): void {
    const clamped = Math.max(0, Math.min(0.1, dt));
    if (this.activeClipSource && this.analyser) {
      this.analyser.getByteTimeDomainData(this.analyserBuf);
      let sumSq = 0;
      for (let i = 0; i < this.analyserBuf.length; i++) {
        const v = (this.analyserBuf[i] - 128) / 128;
        sumSq += v * v;
      }
      const rms = Math.sqrt(sumSq / this.analyserBuf.length);
      const voiceEnergy = Math.min(1, rms * 3.8 + (this.isMuted() ? 0.25 : 0));
      this.energy = Math.max(voiceEnergy, this.energy * Math.exp(-clamped * 5.0));
    } else {
      this.energy *= Math.exp(-clamped * 4.8);
      if (this.energy < 0.005) this.energy = 0;
    }
    this.applySpatialMix();
  }

  dispose(): void {
    if (this.disposed) return;
    this.disposed = true;
    this.stopClip();
    try {
      this.inputGain?.disconnect();
      this.analyser?.disconnect();
      this.hpFilter?.disconnect();
      this.lpFilter?.disconnect();
      this.shaper?.disconnect();
      this.delay?.disconnect();
      this.delayGain?.disconnect();
      this.outGain?.disconnect();
    } catch {
      // ignore
    }
    this.inputGain = null;
    this.analyser = null;
    this.hpFilter = null;
    this.lpFilter = null;
    this.shaper = null;
    this.delay = null;
    this.delayGain = null;
    this.outGain = null;
    this.clipCache.clear();
  }

  private ensureGraph(): AudioContext | null {
    if (this.inputGain && this.ctx) return this.ctx;
    const ctx = this.getAudioContext();
    if (!ctx) return null;
    this.ctx = ctx;

    const input = ctx.createGain();
    input.gain.value = 1.0;

    const analyser = ctx.createAnalyser();
    analyser.fftSize = 128;

    // PA horn bandpass: 380 Hz - 3100 Hz
    const hp = ctx.createBiquadFilter();
    hp.type = "highpass";
    hp.frequency.value = 380;
    hp.Q.value = 0.8;

    const lp = ctx.createBiquadFilter();
    lp.type = "lowpass";
    lp.frequency.value = 3100;
    lp.Q.value = 0.85;

    // Subtle analog PA saturation
    const shaper = ctx.createWaveShaper();
    shaper.curve = createSoftClipCurve(256, 1.35);
    shaper.oversample = "2x";

    // Subtle stadium slapback echo (135ms)
    const delay = ctx.createDelay(0.4);
    delay.delayTime.value = 0.135;
    const delayGain = ctx.createGain();
    delayGain.gain.value = 0.2;

    const out = ctx.createGain();
    out.gain.value = 0.65;

    input.connect(analyser);
    analyser.connect(hp);
    hp.connect(lp);
    lp.connect(shaper);
    shaper.connect(out);
    shaper.connect(delay);
    delay.connect(delayGain);
    delayGain.connect(out);
    out.connect(ctx.destination);

    this.inputGain = input;
    this.analyser = analyser;
    this.hpFilter = hp;
    this.lpFilter = lp;
    this.shaper = shaper;
    this.delay = delay;
    this.delayGain = delayGain;
    this.outGain = out;
    this.applySpatialMix();
    return ctx;
  }

  private applySpatialMix(): void {
    if (!this.ctx || !this.lpFilter || !this.outGain || !this.delayGain) return;
    const now = this.ctx.currentTime;
    if (this.isMuted()) {
      this.outGain.gain.setTargetAtTime(0, now, 0.06);
      return;
    }
    if (this.inInterior) {
      // Muffled distant outdoor campus broadcast heard through classroom/hall windows
      this.lpFilter.frequency.setTargetAtTime(680, now, 0.12);
      this.delayGain.gain.setTargetAtTime(0.08, now, 0.12);
      this.outGain.gain.setTargetAtTime(0.18, now, 0.12);
      return;
    }

    const norm = Math.max(0, 1 - this.distanceM / MAX_PA_AUDIBLE_DIST);
    const gain = 0.14 + 0.62 * Math.pow(norm, 1.35);
    const cutoff = 1850 + 1350 * norm;
    this.lpFilter.frequency.setTargetAtTime(cutoff, now, 0.1);
    this.delayGain.gain.setTargetAtTime(0.14 + 0.14 * (1 - norm), now, 0.1);
    this.outGain.gain.setTargetAtTime(norm > 0 ? gain : 0, now, 0.1);
  }
}

function createSoftClipCurve(samples: number, amount: number): Float32Array<ArrayBuffer> {
  const buf = new ArrayBuffer(samples * 4);
  const curve = new Float32Array(buf);
  for (let i = 0; i < samples; i++) {
    const x = (i * 2) / (samples - 1) - 1;
    curve[i] = Math.tanh(x * amount) / Math.tanh(amount);
  }
  return curve;
}
