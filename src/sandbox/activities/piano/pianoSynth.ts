export interface PianoSampleZone {
  readonly midi: number;
  readonly url: string;
}

/**
 * Same-origin lazy Yamaha C5 piano sample anchors (copied from assets/audio/piano/ -> dist/audio/piano/).
 * Loaded strictly on demand inside prime() (0 requests on cold start or passive room visits),
 * pitch-shifted via native AudioBufferSourceNode.playbackRate across all 88 keys.
 */
export const PIANO_SAMPLE_ZONES: readonly PianoSampleZone[] = [
  { midi: 36, url: "./audio/piano/c2.mp3" },
  { midi: 45, url: "./audio/piano/a2.mp3" },
  { midi: 54, url: "./audio/piano/fs3.mp3" },
  { midi: 63, url: "./audio/piano/ds4.mp3" },
  { midi: 72, url: "./audio/piano/c5.mp3" },
  { midi: 81, url: "./audio/piano/a5.mp3" },
  { midi: 90, url: "./audio/piano/fs6.mp3" },
];

export type PianoAcousticSpace = "interior" | "exterior";

interface ActiveVoice {
  midi: number;
  startedAt: number;
  stop: (atTime: number) => void;
}

const MAX_VOICES = 16;
const SPECTRUM_BANDS = 32;
const EXTERIOR_BLEED_MAX_DIST = 58.0;

function midiToHz(midi: number): number {
  return 440 * Math.pow(2, (midi - 69) / 12);
}

/**
 * Sample-ready concert piano Web Audio engine with procedural acoustic fallback,
 * stereo concert-hall convolver reverb, 16-voice polyphony cap, 32-band harmonic
 * spectrum feed, and 600 Hz exterior wall-muffled bleed routing.
 */
export class PianoSynth {
  private ctx: AudioContext | null = null;
  private busInput: GainNode | null = null;
  private wallFilter: BiquadFilterNode | null = null;
  private spaceGain: GainNode | null = null;
  private dryGain: GainNode | null = null;
  private wetGain: GainNode | null = null;
  private reverb: ConvolverNode | null = null;
  private compressor: DynamicsCompressorNode | null = null;
  private hammerNoiseBuffer: AudioBuffer | null = null;

  private readonly sampleBuffers = new Map<number, AudioBuffer>();
  private sampleLoadStarted = false;

  private readonly voices: ActiveVoice[] = [];
  private readonly heldVoices = new Map<number, ActiveVoice>();
  private readonly bars = new Float32Array(SPECTRUM_BANDS);
  private readonly peaks = new Float32Array(SPECTRUM_BANDS);

  private space: PianoAcousticSpace = "interior";
  private exteriorDistance = 0;
  private disposed = false;

  constructor(
    private readonly getAudioContext: () => AudioContext | null,
    private readonly isMuted: () => boolean,
  ) {}

  getSampleCount(): number {
    return this.sampleBuffers.size;
  }

  getSpectrumBars(): readonly number[] {
    return this.bars as unknown as readonly number[];
  }

  getSpectrumPeaks(): readonly number[] {
    return this.peaks as unknown as readonly number[];
  }

  /** Lazily ensure AudioContext and optional sample pack (never called on cold start). */
  prime(): void {
    if (this.disposed) return;
    const ctx = this.ensureGraph();
    if (ctx && ctx.state === "suspended" && !this.isMuted()) {
      void ctx.resume?.().catch(() => {});
    }
    if (ctx && !this.sampleLoadStarted && PIANO_SAMPLE_ZONES.length > 0) {
      this.sampleLoadStarted = true;
      void this.loadSamples(ctx);
    }
  }

  setAcousticSpace(space: PianoAcousticSpace, exteriorDistanceMeters = 0): void {
    this.space = space;
    this.exteriorDistance = Math.max(0, exteriorDistanceMeters);
    this.applyAcousticRouting();
  }

  /** Play a timed note (used by auto-play and recording playback). */
  playNote(midi: number, velocity = 0.78, durationSec = 0.65): void {
    if (this.disposed) return;
    const clampedMidi = Math.max(21, Math.min(108, Math.round(midi)));
    const vel = Math.max(0.08, Math.min(1, velocity));
    this.injectSpectrum(clampedMidi, vel);

    if (this.isMuted()) return;
    if (this.space === "exterior" && this.exteriorDistance >= EXTERIOR_BLEED_MAX_DIST) return;

    const ctx = this.ensureGraph();
    if (!ctx || !this.busInput) return;
    if (ctx.state === "suspended") {
      void ctx.resume?.().catch(() => {});
    }

    const dur = Math.max(0.12, Math.min(4.2, durationSec));
    const voice = this.spawnVoice(ctx, clampedMidi, vel, dur);
    if (voice) this.registerVoice(voice);
  }

  /** Start a sustained note (used by manual keyboard/touch press). */
  noteOn(midi: number, velocity = 0.82): void {
    if (this.disposed) return;
    const clampedMidi = Math.max(21, Math.min(108, Math.round(midi)));
    const vel = Math.max(0.08, Math.min(1, velocity));
    this.injectSpectrum(clampedMidi, vel);

    if (this.isMuted()) return;
    const ctx = this.ensureGraph();
    if (!ctx || !this.busInput) return;
    if (ctx.state === "suspended") {
      void ctx.resume?.().catch(() => {});
    }

    const prev = this.heldVoices.get(clampedMidi);
    if (prev) {
      prev.stop(ctx.currentTime);
      this.heldVoices.delete(clampedMidi);
    }

    const registerDecay = 2.9 - ((clampedMidi - 21) / 87) * 1.6;
    const voice = this.spawnVoice(ctx, clampedMidi, vel, Math.max(1.1, registerDecay));
    if (voice) {
      this.registerVoice(voice);
      this.heldVoices.set(clampedMidi, voice);
    }
  }

  noteOff(midi: number): void {
    if (this.disposed) return;
    const clampedMidi = Math.max(21, Math.min(108, Math.round(midi)));
    const held = this.heldVoices.get(clampedMidi);
    if (!held) return;
    this.heldVoices.delete(clampedMidi);
    const now = this.ctx?.currentTime ?? 0;
    held.stop(now);
  }

  stopAll(): void {
    const now = this.ctx?.currentTime ?? 0;
    for (const v of this.voices) {
      try {
        v.stop(now);
      } catch {
        // ignore
      }
    }
    this.voices.length = 0;
    this.heldVoices.clear();
  }

  update(dt: number): void {
    const clampedDt = Math.max(0, Math.min(0.1, dt));
    const decay = Math.exp(-clampedDt * 5.2);
    const peakFall = clampedDt * 0.58;
    for (let i = 0; i < SPECTRUM_BANDS; i++) {
      this.bars[i] *= decay;
      if (this.bars[i] < 0.004) this.bars[i] = 0;
      if (this.bars[i] > this.peaks[i]) {
        this.peaks[i] = this.bars[i];
      } else {
        this.peaks[i] = Math.max(0, this.peaks[i] - peakFall);
      }
    }
    this.applyAcousticRouting();
  }

  dispose(): void {
    if (this.disposed) return;
    this.disposed = true;
    this.stopAll();
    try {
      this.busInput?.disconnect();
      this.wallFilter?.disconnect();
      this.dryGain?.disconnect();
      this.wetGain?.disconnect();
      this.reverb?.disconnect();
      this.spaceGain?.disconnect();
      this.compressor?.disconnect();
    } catch {
      // ignore
    }
    this.busInput = null;
    this.wallFilter = null;
    this.dryGain = null;
    this.wetGain = null;
    this.reverb = null;
    this.spaceGain = null;
    this.compressor = null;
    this.sampleBuffers.clear();
  }

  private ensureGraph(): AudioContext | null {
    if (this.busInput && this.ctx) return this.ctx;
    const ctx = this.getAudioContext();
    if (!ctx) return null;
    this.ctx = ctx;

    const input = ctx.createGain();
    input.gain.value = 1.0;

    const wallFilter = ctx.createBiquadFilter();
    wallFilter.type = "lowpass";
    wallFilter.frequency.value = 16000;
    wallFilter.Q.value = 0.7;

    const dry = ctx.createGain();
    dry.gain.value = 0.76;

    const wet = ctx.createGain();
    wet.gain.value = 0.34;

    const reverb = ctx.createConvolver();
    reverb.buffer = this.createHallImpulse(ctx, 1.35);

    const spaceGain = ctx.createGain();
    spaceGain.gain.value = 0.92;

    const compressor = ctx.createDynamicsCompressor();
    compressor.threshold.value = -14;
    compressor.knee.value = 18;
    compressor.ratio.value = 3.5;
    compressor.attack.value = 0.005;
    compressor.release.value = 0.16;

    input.connect(wallFilter);
    wallFilter.connect(dry);
    wallFilter.connect(reverb);
    reverb.connect(wet);
    dry.connect(spaceGain);
    wet.connect(spaceGain);
    spaceGain.connect(compressor);
    compressor.connect(ctx.destination);

    this.busInput = input;
    this.wallFilter = wallFilter;
    this.dryGain = dry;
    this.wetGain = wet;
    this.reverb = reverb;
    this.spaceGain = spaceGain;
    this.compressor = compressor;
    this.hammerNoiseBuffer = this.createHammerNoise(ctx);

    this.applyAcousticRouting();
    return ctx;
  }

  private applyAcousticRouting(): void {
    if (!this.ctx || !this.wallFilter || !this.spaceGain || !this.dryGain || !this.wetGain) return;
    const now = this.ctx.currentTime;
    if (this.isMuted()) {
      this.spaceGain.gain.setTargetAtTime(0, now, 0.05);
      return;
    }
    if (this.space === "interior") {
      this.wallFilter.frequency.setTargetAtTime(16000, now, 0.08);
      this.wallFilter.Q.setTargetAtTime(0.7, now, 0.08);
      this.dryGain.gain.setTargetAtTime(0.76, now, 0.08);
      this.wetGain.gain.setTargetAtTime(0.34, now, 0.08);
      this.spaceGain.gain.setTargetAtTime(0.92, now, 0.08);
      return;
    }

    // Exterior 600 Hz wall-muffled bleed attenuated smoothly by distance from auditorium wall
    const d = this.exteriorDistance;
    const norm = Math.max(0, 1 - d / EXTERIOR_BLEED_MAX_DIST);
    const atten = norm > 0 ? 0.56 * norm * norm : 0;
    const cutoff = 600 + 80 * norm;
    this.wallFilter.frequency.setTargetAtTime(cutoff, now, 0.12);
    this.wallFilter.Q.setTargetAtTime(0.85, now, 0.12);
    this.dryGain.gain.setTargetAtTime(0.55, now, 0.12);
    this.wetGain.gain.setTargetAtTime(0.45, now, 0.12);
    this.spaceGain.gain.setTargetAtTime(atten, now, 0.12);
  }

  private async loadSamples(ctx: AudioContext): Promise<void> {
    await Promise.all(
      PIANO_SAMPLE_ZONES.map(async (zone) => {
        try {
          const resp = await fetch(zone.url);
          if (!resp.ok) return;
          const arr = await resp.arrayBuffer();
          if (this.disposed) return;
          const decoded = await ctx.decodeAudioData(arr);
          if (!this.disposed) {
            this.sampleBuffers.set(zone.midi, decoded);
          }
        } catch {
          // keep procedural fallback cleanly
        }
      }),
    );
  }

  private findNearestSample(midi: number): { midi: number; buffer: AudioBuffer } | null {
    if (this.sampleBuffers.size === 0) return null;
    let bestMidi = -1;
    let bestDist = Infinity;
    for (const key of this.sampleBuffers.keys()) {
      const dist = Math.abs(key - midi);
      if (dist < bestDist) {
        bestDist = dist;
        bestMidi = key;
      }
    }
    if (bestMidi < 0) return null;
    const buffer = this.sampleBuffers.get(bestMidi);
    return buffer ? { midi: bestMidi, buffer } : null;
  }

  private registerVoice(voice: ActiveVoice): void {
    this.voices.push(voice);
    while (this.voices.length > MAX_VOICES) {
      const oldest = this.voices.shift();
      if (oldest) {
        try {
          oldest.stop(this.ctx?.currentTime ?? 0);
        } catch {
          // ignore
        }
      }
    }
  }

  private spawnVoice(
    ctx: AudioContext,
    midi: number,
    velocity: number,
    durationSec: number,
  ): ActiveVoice | null {
    if (!this.busInput) return null;
    const sample = this.findNearestSample(midi);
    if (sample) {
      return this.spawnSampleVoice(ctx, sample.midi, sample.buffer, midi, velocity, durationSec);
    }
    return this.spawnAcousticSynthVoice(ctx, midi, velocity, durationSec);
  }

  private spawnSampleVoice(
    ctx: AudioContext,
    anchorMidi: number,
    buffer: AudioBuffer,
    midi: number,
    velocity: number,
    durationSec: number,
  ): ActiveVoice {
    const now = ctx.currentTime;
    const src = ctx.createBufferSource();
    src.buffer = buffer;
    src.playbackRate.value = Math.pow(2, (midi - anchorMidi) / 12);

    // Velocity-sensitive tone filter for authentic acoustic piano touch dynamics
    const tone = ctx.createBiquadFilter();
    tone.type = "lowpass";
    tone.frequency.value = 1800 + velocity * 7800;

    const gain = ctx.createGain();
    const peak = velocity * 0.54;
    const holdDur = Math.min(durationSec, 2.15);
    gain.gain.setValueAtTime(0.0001, now);
    gain.gain.linearRampToValueAtTime(peak, now + 0.004);
    gain.gain.setValueAtTime(peak, now + holdDur);
    gain.gain.exponentialRampToValueAtTime(0.0001, now + holdDur + 0.24);

    src.connect(tone);
    tone.connect(gain);
    gain.connect(this.busInput!);
    src.start(now);
    src.stop(now + holdDur + 0.28);

    let stopped = false;
    const voice: ActiveVoice = {
      midi,
      startedAt: now,
      stop: (atTime: number) => {
        if (stopped) return;
        stopped = true;
        const t = Math.max(now + 0.01, atTime);
        try {
          gain.gain.cancelScheduledValues(t);
          gain.gain.setValueAtTime(Math.max(0.0001, gain.gain.value), t);
          gain.gain.exponentialRampToValueAtTime(0.0001, t + 0.16);
          src.stop(t + 0.18);
        } catch {
          // ignore
        }
      },
    };
    src.onended = () => {
      stopped = true;
      const idx = this.voices.indexOf(voice);
      if (idx >= 0) this.voices.splice(idx, 1);
      try {
        tone.disconnect();
        gain.disconnect();
      } catch {
        // ignore
      }
    };
    return voice;
  }

  /** Warm acoustic grand/upright piano synthesis with slight string inharmonicity & felt hammer transient. */
  private spawnAcousticSynthVoice(
    ctx: AudioContext,
    midi: number,
    velocity: number,
    durationSec: number,
  ): ActiveVoice {
    const now = ctx.currentTime;
    const freq = midiToHz(midi);
    const registerNorm = Math.max(0, Math.min(1, (midi - 21) / 87));
    const decayTime = Math.max(durationSec, 2.3 - registerNorm * 1.35);

    const voiceOut = ctx.createGain();
    const toneFilter = ctx.createBiquadFilter();
    toneFilter.type = "lowpass";
    const startBright = Math.min(9500, freq * (5.2 + velocity * 3.8));
    const sustainBright = Math.min(3400, freq * (2.1 + velocity * 0.9));
    toneFilter.frequency.setValueAtTime(startBright, now);
    toneFilter.frequency.exponentialRampToValueAtTime(Math.max(220, sustainBright), now + 0.34);

    const amp = velocity * (0.28 - registerNorm * 0.05);
    voiceOut.gain.setValueAtTime(0.0001, now);
    voiceOut.gain.linearRampToValueAtTime(amp, now + 0.0045);
    voiceOut.gain.exponentialRampToValueAtTime(amp * 0.42, now + Math.min(0.24, decayTime * 0.35));
    voiceOut.gain.exponentialRampToValueAtTime(0.0001, now + decayTime + 0.22);

    toneFilter.connect(voiceOut);
    voiceOut.connect(this.busInput!);

    const oscs: OscillatorNode[] = [];
    // Fundamental + slightly detuned unison string + warm 2nd/3rd/4th partials
    const partials: Array<{ ratio: number; type: OscillatorType; gain: number; detune: number }> = [
      { ratio: 1.0, type: "triangle", gain: 0.62, detune: -1.4 },
      { ratio: 1.0, type: "sine", gain: 0.34, detune: 1.6 },
      { ratio: 2.0012, type: "sine", gain: 0.26, detune: 0 },
      { ratio: 3.004, type: "sine", gain: 0.11 * (1 - registerNorm * 0.45), detune: 0 },
      { ratio: 4.01, type: "sine", gain: 0.045 * (1 - registerNorm * 0.6), detune: 0 },
    ];

    const stopAt = now + decayTime + 0.26;
    for (const p of partials) {
      if (freq * p.ratio > 12500) continue;
      const osc = ctx.createOscillator();
      const pg = ctx.createGain();
      osc.type = p.type;
      osc.frequency.setValueAtTime(freq * p.ratio, now);
      if (p.detune) osc.detune.setValueAtTime(p.detune, now);
      pg.gain.value = p.gain;
      osc.connect(pg);
      pg.connect(toneFilter);
      osc.start(now);
      osc.stop(stopAt);
      oscs.push(osc);
    }

    // Subtle felt hammer thump on attack
    if (this.hammerNoiseBuffer) {
      const nSrc = ctx.createBufferSource();
      nSrc.buffer = this.hammerNoiseBuffer;
      const bp = ctx.createBiquadFilter();
      bp.type = "bandpass";
      bp.frequency.value = Math.min(3600, Math.max(420, freq * 2.4));
      bp.Q.value = 1.6;
      const ng = ctx.createGain();
      ng.gain.setValueAtTime(velocity * 0.13, now);
      ng.gain.exponentialRampToValueAtTime(0.0001, now + 0.024);
      nSrc.connect(bp);
      bp.connect(ng);
      ng.connect(voiceOut);
      nSrc.start(now);
      nSrc.stop(now + 0.03);
    }

    let stopped = false;
    const voice: ActiveVoice = {
      midi,
      startedAt: now,
      stop: (atTime: number) => {
        if (stopped) return;
        stopped = true;
        const t = Math.max(now + 0.015, atTime);
        try {
          voiceOut.gain.cancelScheduledValues(t);
          voiceOut.gain.setValueAtTime(Math.max(0.0001, voiceOut.gain.value), t);
          voiceOut.gain.exponentialRampToValueAtTime(0.0001, t + 0.14);
          for (const osc of oscs) {
            try {
              osc.stop(t + 0.16);
            } catch {
              // ignore
            }
          }
        } catch {
          // ignore
        }
      },
    };

    const primary = oscs[0];
    if (primary) {
      primary.onended = () => {
        stopped = true;
        const idx = this.voices.indexOf(voice);
        if (idx >= 0) this.voices.splice(idx, 1);
        try {
          toneFilter.disconnect();
          voiceOut.disconnect();
        } catch {
          // ignore
        }
      };
    }
    return voice;
  }

  private injectSpectrum(midi: number, velocity: number): void {
    const norm = Math.max(0, Math.min(1, (midi - 24) / 78));
    const center = norm * (SPECTRUM_BANDS - 1);
    const boost = 0.45 + velocity * 0.55;
    for (let i = 0; i < SPECTRUM_BANDS; i++) {
      const dist = Math.abs(i - center);
      if (dist < 2.6) {
        const w = Math.exp(-dist * dist * 0.55) * boost;
        this.bars[i] = Math.min(1, Math.max(this.bars[i], w));
      }
      // Gentle upper-octave harmonic bloom
      const harmCenter = Math.min(SPECTRUM_BANDS - 1, center + 5.5);
      const hDist = Math.abs(i - harmCenter);
      if (hDist < 2.0) {
        const hw = Math.exp(-hDist * hDist * 0.7) * boost * 0.42;
        this.bars[i] = Math.min(1, Math.max(this.bars[i], hw));
      }
      if (this.bars[i] > this.peaks[i]) {
        this.peaks[i] = this.bars[i];
      }
    }
  }

  private createHallImpulse(ctx: AudioContext, durationSec: number): AudioBuffer {
    const len = Math.max(1, Math.floor(ctx.sampleRate * durationSec));
    const buf = ctx.createBuffer(2, len, ctx.sampleRate);
    for (let ch = 0; ch < 2; ch++) {
      const data = buf.getChannelData(ch);
      let lp = 0;
      for (let i = 0; i < len; i++) {
        const t = i / len;
        const env = Math.pow(1 - t, 2.7);
        const white = Math.random() * 2 - 1;
        lp = lp * 0.62 + white * 0.38;
        data[i] = lp * env * 0.45;
      }
    }
    return buf;
  }

  private createHammerNoise(ctx: AudioContext): AudioBuffer {
    const len = Math.max(1, Math.floor(ctx.sampleRate * 0.04));
    const buf = ctx.createBuffer(1, len, ctx.sampleRate);
    const data = buf.getChannelData(0);
    for (let i = 0; i < len; i++) {
      data[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / len, 2.0);
    }
    return buf;
  }
}
