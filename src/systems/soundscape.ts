import type { MoodMode } from "./atmosphere";

const WATER_SOURCES: Array<{ pos: [number, number]; radius: number }> = [
  { pos: [1.5, -64.0], radius: 22.0 }, // reflecting pond
  { pos: [5.0, 45.5], radius: 24.0 },  // morning pond waterfall
];

export class CampusSoundscape {
  private ctx: AudioContext | null = null;
  private masterGain: GainNode | null = null;
  private windGain: GainNode | null = null;
  private waterGain: GainNode | null = null;
  private enabled = false;
  private userMuted = false;
  private chirpTimer = 3.5;

  isEnabled(): boolean {
    return this.enabled;
  }

  /** True only when the user explicitly muted audio off after enabling it. */
  isUserMuted(): boolean {
    return this.userMuted;
  }

  /** Expose the shared AudioContext for V3 AudioBus without altering V2 toggle() semantics. */
  ensureSharedAudioContext(): AudioContext | null {
    if (!this.ensureContext()) return null;
    return this.ctx;
  }

  private ensureContext(): boolean {
    if (this.ctx) return true;
    const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
    if (!AudioCtx) return false;
    try {
      const ctx = new AudioCtx();
      const master = ctx.createGain();
      master.gain.value = 0.0;
      master.connect(ctx.destination);

      // Shared 2-second soft pink-ish noise buffer (0 KB external audio!)
      const len = ctx.sampleRate * 2;
      const buf = ctx.createBuffer(1, len, ctx.sampleRate);
      const data = buf.getChannelData(0);
      let b0 = 0;
      let b1 = 0;
      let b2 = 0;
      for (let i = 0; i < len; i++) {
        const w = Math.random() * 2 - 1;
        b0 = 0.997 * b0 + w * 0.029;
        b1 = 0.985 * b1 + w * 0.032;
        b2 = 0.950 * b2 + w * 0.048;
        data[i] = (b0 + b1 + b2 + w * 0.02) * 0.6;
      }

      // Gentle breeze layer
      const windSrc = ctx.createBufferSource();
      windSrc.buffer = buf;
      windSrc.loop = true;
      const windFilter = ctx.createBiquadFilter();
      windFilter.type = "lowpass";
      windFilter.frequency.value = 340;
      const windGain = ctx.createGain();
      windGain.gain.value = 0.08;
      windSrc.connect(windFilter);
      windFilter.connect(windGain);
      windGain.connect(master);
      windSrc.start();

      // Gentle pond/fountain murmur layer
      const waterSrc = ctx.createBufferSource();
      waterSrc.buffer = buf;
      waterSrc.loop = true;
      const waterFilter = ctx.createBiquadFilter();
      waterFilter.type = "bandpass";
      waterFilter.frequency.value = 1150;
      waterFilter.Q.value = 0.7;
      const waterGain = ctx.createGain();
      waterGain.gain.value = 0.0;
      waterSrc.connect(waterFilter);
      waterFilter.connect(waterGain);
      waterGain.connect(master);
      waterSrc.start();

      this.ctx = ctx;
      this.masterGain = master;
      this.windGain = windGain;
      this.waterGain = waterGain;
      return true;
    } catch {
      return false;
    }
  }

  toggle(): boolean {
    if (!this.enabled) {
      if (!this.ensureContext() || !this.ctx || !this.masterGain) return false;
      void this.ctx.resume?.();
      this.masterGain.gain.setTargetAtTime(0.45, this.ctx.currentTime, 0.25);
      this.enabled = true;
      this.userMuted = false;
    } else {
      if (this.ctx && this.masterGain) {
        this.masterGain.gain.setTargetAtTime(0.0, this.ctx.currentTime, 0.2);
      }
      this.enabled = false;
      this.userMuted = true;
    }
    return this.enabled;
  }

  private playChirp(): void {
    if (!this.ctx || !this.masterGain) return;
    const t = this.ctx.currentTime;
    const osc = this.ctx.createOscillator();
    const g = this.ctx.createGain();
    const base = 2400 + Math.random() * 1400;
    osc.type = "sine";
    osc.frequency.setValueAtTime(base, t);
    osc.frequency.exponentialRampToValueAtTime(base * (1.18 + Math.random() * 0.14), t + 0.09);
    osc.frequency.exponentialRampToValueAtTime(base * 0.94, t + 0.22);
    g.gain.setValueAtTime(0.0001, t);
    g.gain.linearRampToValueAtTime(0.028, t + 0.03);
    g.gain.exponentialRampToValueAtTime(0.0001, t + 0.24);
    osc.connect(g);
    g.connect(this.masterGain);
    osc.start(t);
    osc.stop(t + 0.26);
  }

  playBallKick(intensity = 0.7): void {
    if (!this.enabled || !this.ctx || !this.masterGain) return;
    const t = this.ctx.currentTime;
    const vol = Math.min(1, Math.max(0.2, intensity)) * 0.34;
    const osc = this.ctx.createOscillator();
    const g = this.ctx.createGain();
    osc.type = "triangle";
    osc.frequency.setValueAtTime(160 + intensity * 45, t);
    osc.frequency.exponentialRampToValueAtTime(48, t + 0.13);
    g.gain.setValueAtTime(0.001, t);
    g.gain.linearRampToValueAtTime(vol, t + 0.008);
    g.gain.exponentialRampToValueAtTime(0.0001, t + 0.15);
    osc.connect(g);
    g.connect(this.masterGain);
    osc.start(t);
    osc.stop(t + 0.17);
  }

  playPostClang(): void {
    if (!this.enabled || !this.ctx || !this.masterGain) return;
    const t = this.ctx.currentTime;
    for (const [freq, amp, dur] of [
      [580, 0.20, 0.32],
      [1140, 0.11, 0.24],
    ]) {
      const osc = this.ctx.createOscillator();
      const g = this.ctx.createGain();
      osc.type = "sine";
      osc.frequency.setValueAtTime(freq, t);
      g.gain.setValueAtTime(0.001, t);
      g.gain.linearRampToValueAtTime(amp, t + 0.004);
      g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
      osc.connect(g);
      g.connect(this.masterGain);
      osc.start(t);
      osc.stop(t + dur + 0.02);
    }
  }

  playGoalCheer(): void {
    if (!this.enabled || !this.ctx || !this.masterGain) return;
    const t = this.ctx.currentTime;
    // Crisp stadium triad fanfare celebrating a goal
    for (const [freq, offset, dur] of [
      [523.25, 0.0, 0.24],
      [659.25, 0.11, 0.26],
      [783.99, 0.22, 0.32],
      [1046.5, 0.34, 0.48],
    ]) {
      const osc = this.ctx.createOscillator();
      const g = this.ctx.createGain();
      osc.type = "triangle";
      osc.frequency.setValueAtTime(freq, t + offset);
      g.gain.setValueAtTime(0.001, t + offset);
      g.gain.linearRampToValueAtTime(0.14, t + offset + 0.02);
      g.gain.exponentialRampToValueAtTime(0.0001, t + offset + dur);
      osc.connect(g);
      g.connect(this.masterGain);
      osc.start(t + offset);
      osc.stop(t + offset + dur + 0.03);
    }
  }

  update(dt: number, playerPos: [number, number, number], inInterior: boolean, mood: MoodMode): void {
    if (!this.enabled || !this.ctx || !this.windGain || !this.waterGain) return;
    const now = this.ctx.currentTime;

    if (inInterior) {
      this.windGain.gain.setTargetAtTime(0.015, now, 0.25);
      this.waterGain.gain.setTargetAtTime(0.0, now, 0.25);
      return;
    }

    let waterProximity = 0;
    for (const src of WATER_SOURCES) {
      const dx = playerPos[0] - src.pos[0];
      const dy = playerPos[1] - src.pos[1];
      const d = Math.hypot(dx, dy);
      const p = Math.max(0, 1 - d / src.radius);
      if (p > waterProximity) waterProximity = p;
    }

    this.windGain.gain.setTargetAtTime(mood === "dusk" ? 0.06 : 0.095, now, 0.3);
    this.waterGain.gain.setTargetAtTime(waterProximity * waterProximity * 0.28, now, 0.25);

    if (mood !== "dusk") {
      this.chirpTimer -= dt;
      if (this.chirpTimer <= 0) {
        this.playChirp();
        this.chirpTimer = 3.8 + Math.random() * 5.2;
      }
    }
  }
}
