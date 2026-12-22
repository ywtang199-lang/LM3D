import type { CampusSoundscape } from "../systems/soundscape";

export interface PianoNoteOptions {
  velocity?: number;
  durationSec?: number;
  sustain?: boolean;
  /** Route through 600 Hz wall-muffled filter (for exterior auditorium bleed) */
  muffled?: boolean;
  /** Soft music-box timbre used in One More Try dusk finale */
  musicBox?: boolean;
  /** Route through Rostrum PA loudspeaker bandpass filter */
  paBroadcast?: boolean;
}

const MAX_POLYPHONY = 16;

function midiToFreq(midi: number): number {
  return 440 * Math.pow(2, (midi - 69) / 12);
}

/**
 * Zero-asset Web Audio synthesis bus attached cleanly to CampusSoundscape's shared AudioContext.
 * Powers B-group piano auto/manual play, basketball SFX, Rostrum PA broadcast, and A-group finale music box.
 */
export class AudioBus {
  private ctx: AudioContext | null = null;
  private busMaster: GainNode | null = null;
  private musicGain: GainNode | null = null;
  private muffledFilter: BiquadFilterNode | null = null;
  private paFilter: BiquadFilterNode | null = null;
  private paGain: GainNode | null = null;
  private sportsGain: GainNode | null = null;
  private analyser: AnalyserNode | null = null;
  private pianoWave: PeriodicWave | null = null;
  private activeVoices = 0;
  private spectrumBuf: Uint8Array<ArrayBuffer> | null = null;

  constructor(private readonly soundscape: CampusSoundscape) {}

  private ensureGraph(): boolean {
    const ctx = this.soundscape.ensureSharedAudioContext();
    if (!ctx) return false;
    if (this.ctx === ctx && this.busMaster) {
      if (ctx.state === "suspended") void ctx.resume?.();
      this.syncMuteState();
      return true;
    }

    this.ctx = ctx;
    const master = ctx.createGain();
    master.gain.value = this.soundscape.isUserMuted() ? 0 : 0.72;
    master.connect(ctx.destination);

    // Music bus (auditorium piano + music box) -> analyser -> master
    const music = ctx.createGain();
    music.gain.value = 0.85;
    const analyser = ctx.createAnalyser();
    analyser.fftSize = 64;
    analyser.smoothingTimeConstant = 0.78;
    music.connect(analyser);
    analyser.connect(master);

    // Wall-muffled 600 Hz lowpass branch for exterior auditorium piano bleed
    const muffled = ctx.createBiquadFilter();
    muffled.type = "lowpass";
    muffled.frequency.value = 600;
    muffled.Q.value = 0.7;
    muffled.connect(master);

    // Rostrum PA loudspeaker bandpass chain (380 Hz - 3100 Hz)
    const paHigh = ctx.createBiquadFilter();
    paHigh.type = "highpass";
    paHigh.frequency.value = 380;
    const paLow = ctx.createBiquadFilter();
    paLow.type = "lowpass";
    paLow.frequency.value = 3100;
    const paGain = ctx.createGain();
    paGain.gain.value = 0.55;
    paHigh.connect(paLow);
    paLow.connect(paGain);
    paGain.connect(analyser);

    // Sports SFX bus (basketball bounce, rim clank, backboard, swish)
    const sports = ctx.createGain();
    sports.gain.value = 0.8;
    sports.connect(master);

    // Warm piano additive harmonics wave
    const real = new Float32Array([0, 1.0, 0.52, 0.30, 0.16, 0.09, 0.05, 0.03, 0.015]);
    const imag = new Float32Array(real.length);
    this.pianoWave = ctx.createPeriodicWave(real, imag, { disableNormalization: false });

    this.busMaster = master;
    this.musicGain = music;
    this.muffledFilter = muffled;
    this.paFilter = paHigh;
    this.paGain = paGain;
    this.sportsGain = sports;
    this.analyser = analyser;
    this.spectrumBuf = new Uint8Array(new ArrayBuffer(analyser.frequencyBinCount));
    if (ctx.state === "suspended") void ctx.resume?.();
    return true;
  }

  syncMuteState(): void {
    if (!this.ctx || !this.busMaster) return;
    const target = this.soundscape.isUserMuted() ? 0.0 : 0.72;
    this.busMaster.gain.setTargetAtTime(target, this.ctx.currentTime, 0.08);
  }

  /** Dynamically adjust Rostrum PA volume by player distance & interior attenuation. */
  setBroadcastGain(gain: number, muffled = false): void {
    if (!this.ctx || !this.paGain) return;
    const clamped = Math.max(0, Math.min(1, gain)) * (muffled ? 0.45 : 0.7);
    this.paGain.gain.setTargetAtTime(clamped, this.ctx.currentTime, 0.12);
  }

  /** Dynamically adjust exterior wall-muffled piano bleed gain (0 when far away). */
  setMuffledPianoGain(gain: number): void {
    if (!this.ctx || !this.muffledFilter) return;
    const freq = 420 + Math.max(0, Math.min(1, gain)) * 280;
    this.muffledFilter.frequency.setTargetAtTime(freq, this.ctx.currentTime, 0.12);
  }

  /** Sample 32-bar normalized spectrum [0..1] for LED audio visualizations. */
  sampleSpectrum(bars = 32): number[] {
    const out = new Array<number>(bars).fill(0);
    if (!this.analyser || !this.spectrumBuf) return out;
    this.analyser.getByteFrequencyData(this.spectrumBuf);
    const len = this.spectrumBuf.length;
    for (let i = 0; i < bars; i++) {
      const idx = Math.min(len - 1, Math.floor((i * len) / bars));
      out[i] = this.spectrumBuf[idx] / 255;
    }
    return out;
  }

  playPianoNote(midi: number, opts: PianoNoteOptions = {}): void {
    if (!this.ensureGraph() || !this.ctx || !this.musicGain || !this.muffledFilter || !this.paFilter) {
      return;
    }
    if (this.soundscape.isUserMuted() || this.activeVoices >= MAX_POLYPHONY) return;

    const ctx = this.ctx;
    const now = ctx.currentTime;
    const vel = Math.max(0.1, Math.min(1.0, opts.velocity ?? 0.72));
    const freq = midiToFreq(midi);
    const dur = opts.durationSec ?? (opts.sustain ? 1.8 : 0.95);

    const osc = ctx.createOscillator();
    if (opts.musicBox) {
      osc.type = "triangle";
    } else if (this.pianoWave) {
      osc.setPeriodicWave(this.pianoWave);
    } else {
      osc.type = "triangle";
    }
    osc.frequency.setValueAtTime(freq, now);

    const filter = ctx.createBiquadFilter();
    filter.type = "lowpass";
    const startCut = opts.musicBox ? 2200 : 900 + vel * 3400;
    filter.frequency.setValueAtTime(startCut, now);
    filter.frequency.exponentialRampToValueAtTime(Math.max(320, startCut * 0.32), now + dur);

    const env = ctx.createGain();
    const peak = vel * (opts.musicBox ? 0.16 : 0.22);
    env.gain.setValueAtTime(0.0001, now);
    env.gain.linearRampToValueAtTime(peak, now + 0.006);
    env.gain.exponentialRampToValueAtTime(0.0001, now + dur + 0.18);

    osc.connect(filter);
    filter.connect(env);
    const dest = opts.paBroadcast
      ? this.paFilter
      : opts.muffled
        ? this.muffledFilter
        : this.musicGain;
    env.connect(dest);

    this.activeVoices++;
    osc.onended = () => {
      this.activeVoices = Math.max(0, this.activeVoices - 1);
      try {
        osc.disconnect();
        filter.disconnect();
        env.disconnect();
      } catch {
        // ignore
      }
    };
    osc.start(now);
    osc.stop(now + dur + 0.22);
  }

  playBasketballBounce(intensity = 0.65, woodFloor = false): void {
    if (!this.ensureGraph() || !this.ctx || !this.sportsGain || this.soundscape.isUserMuted()) return;
    const ctx = this.ctx;
    const now = ctx.currentTime;
    const osc = ctx.createOscillator();
    const g = ctx.createGain();
    osc.type = "sine";
    const startHz = woodFloor ? 105 : 132;
    osc.frequency.setValueAtTime(startHz, now);
    osc.frequency.exponentialRampToValueAtTime(woodFloor ? 52 : 66, now + 0.09);
    g.gain.setValueAtTime(0.001, now);
    g.gain.linearRampToValueAtTime(Math.min(0.32, intensity * 0.28), now + 0.005);
    g.gain.exponentialRampToValueAtTime(0.0001, now + 0.11);
    osc.connect(g);
    g.connect(this.sportsGain);
    osc.start(now);
    osc.stop(now + 0.13);
  }

  playBasketballSwish(): void {
    if (!this.ensureGraph() || !this.ctx || !this.sportsGain || this.soundscape.isUserMuted()) return;
    const ctx = this.ctx;
    const now = ctx.currentTime;
    const len = Math.floor(ctx.sampleRate * 0.28);
    const buf = ctx.createBuffer(1, len, ctx.sampleRate);
    const ch = buf.getChannelData(0);
    for (let i = 0; i < len; i++) ch[i] = (Math.random() * 2 - 1) * (1 - i / len);
    const src = ctx.createBufferSource();
    src.buffer = buf;
    const hp = ctx.createBiquadFilter();
    hp.type = "bandpass";
    hp.frequency.setValueAtTime(3400, now);
    hp.frequency.exponentialRampToValueAtTime(1400, now + 0.25);
    hp.Q.value = 1.4;
    const g = ctx.createGain();
    g.gain.setValueAtTime(0.001, now);
    g.gain.linearRampToValueAtTime(0.26, now + 0.03);
    g.gain.exponentialRampToValueAtTime(0.0001, now + 0.26);
    src.connect(hp);
    hp.connect(g);
    g.connect(this.sportsGain);
    src.start(now);
  }

  playRimClank(): void {
    if (!this.ensureGraph() || !this.ctx || !this.sportsGain || this.soundscape.isUserMuted()) return;
    const ctx = this.ctx;
    const now = ctx.currentTime;
    for (const [freq, amp, dur] of [
      [740, 0.16, 0.22],
      [1490, 0.09, 0.16],
    ]) {
      const osc = ctx.createOscillator();
      const g = ctx.createGain();
      osc.type = "sine";
      osc.frequency.setValueAtTime(freq, now);
      g.gain.setValueAtTime(0.001, now);
      g.gain.linearRampToValueAtTime(amp, now + 0.004);
      g.gain.exponentialRampToValueAtTime(0.0001, now + dur);
      osc.connect(g);
      g.connect(this.sportsGain);
      osc.start(now);
      osc.stop(now + dur + 0.02);
    }
  }

  playSchoolBell(): void {
    if (!this.ensureGraph() || !this.ctx || !this.paFilter || this.soundscape.isUserMuted()) return;
    const notes = [64, 67, 69, 64, 60];
    notes.forEach((midi, idx) => {
      window.setTimeout(() => {
        this.playPianoNote(midi, { velocity: 0.65, durationSec: 0.65, paBroadcast: true });
      }, idx * 240);
    });
  }
}
