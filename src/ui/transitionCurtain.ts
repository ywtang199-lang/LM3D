const LOADING_PILL_DELAY_MS = 120;
const PENDING_FADE_IN_MS = 110;
const COMMIT_REVEAL_MS = 240;
const ABORT_FADE_OUT_MS = 140;
const REDUCED_MOTION_MS = 80;

const EASE_IN_SINK = "cubic-bezier(0.32, 0, 0.67, 0)";
const EASE_OUT_REVEAL = "cubic-bezier(0.22, 1, 0.36, 1)";

export class TransitionCurtain {
  private readonly el: HTMLDivElement;
  private readonly pillEl: HTMLDivElement;
  private readonly labelEl: HTMLSpanElement;
  private readonly reducedMotionQuery: MediaQueryList | null;
  private loadingTimer: number | null = null;
  private hideTimer: number | null = null;
  private revealRaf: number | null = null;
  private pending = false;
  private holding = false;
  private disposed = false;

  constructor(parent: HTMLElement) {
    this.el = document.createElement("div");
    this.el.className = "campus-transition-veil";
    this.el.setAttribute("aria-hidden", "true");
    this.el.dataset.state = "idle";

    this.pillEl = document.createElement("div");
    this.pillEl.className = "campus-transition-pill";

    const dotEl = document.createElement("span");
    dotEl.className = "campus-transition-dot";
    dotEl.setAttribute("aria-hidden", "true");

    this.labelEl = document.createElement("span");
    this.labelEl.className = "campus-transition-label";

    const trackEl = document.createElement("div");
    trackEl.className = "campus-transition-track";
    const progressEl = document.createElement("div");
    progressEl.className = "campus-transition-progress";
    trackEl.appendChild(progressEl);

    this.pillEl.append(dotEl, this.labelEl, trackEl);
    this.el.appendChild(this.pillEl);
    parent.appendChild(this.el);

    this.reducedMotionQuery =
      typeof window !== "undefined" && typeof window.matchMedia === "function"
        ? window.matchMedia("(prefers-reduced-motion: reduce)")
        : null;
  }

  private prefersReducedMotion(): boolean {
    return Boolean(this.reducedMotionQuery?.matches);
  }

  private clearTimers(): void {
    if (this.loadingTimer !== null) {
      window.clearTimeout(this.loadingTimer);
      this.loadingTimer = null;
    }
    if (this.hideTimer !== null) {
      window.clearTimeout(this.hideTimer);
      this.hideTimer = null;
    }
    if (this.revealRaf !== null) {
      window.cancelAnimationFrame(this.revealRaf);
      this.revealRaf = null;
    }
  }

  private scheduleHide(delayMs: number): void {
    if (this.hideTimer !== null) {
      window.clearTimeout(this.hideTimer);
    }
    this.hideTimer = window.setTimeout(() => {
      this.hideTimer = null;
      if (this.disposed || this.pending || this.holding) return;
      this.el.classList.remove("is-visible", "is-loading");
      this.el.dataset.state = "idle";
    }, delayMs + 24);
  }

  private lockPeak(alpha: number): void {
    const clamped = Math.max(0, Math.min(1, alpha));
    this.el.classList.add("is-visible");
    this.el.style.transition = "none";
    this.el.style.opacity = String(clamped);
    // Force style flush so the peak opacity masks the synchronous swap frame.
    void this.el.offsetWidth;
  }

  private revealFromCurrent(fadeOutMs: number): void {
    const effectiveMs = this.prefersReducedMotion() ? REDUCED_MOTION_MS : fadeOutMs;
    this.el.dataset.state = "revealing";
    this.revealRaf = window.requestAnimationFrame(() => {
      this.revealRaf = null;
      if (this.disposed || this.pending || this.holding) return;
      this.el.style.transition = `opacity ${effectiveMs}ms ${EASE_OUT_REVEAL}`;
      this.el.style.opacity = "0";
      this.scheduleHide(effectiveMs);
    });
  }

  /** Begin non-blocking pre-fade while an interior package loads asynchronously. */
  beginPending(label: string): void {
    if (this.disposed) return;
    const wasLoadingVisible = this.el.classList.contains("is-loading");
    this.clearTimers();
    this.pending = true;
    this.holding = false;
    this.labelEl.textContent = `正在推门进入 · ${label}`;
    this.el.dataset.state = "pending";

    const currentOpacity = parseFloat(window.getComputedStyle(this.el).opacity || "0") || 0;
    this.el.classList.add("is-visible");
    if (!wasLoadingVisible) {
      this.el.classList.remove("is-loading");
    }

    const fadeMs = this.prefersReducedMotion() ? REDUCED_MOTION_MS : PENDING_FADE_IN_MS;
    if (currentOpacity < 0.02) {
      this.el.style.transition = "none";
      this.el.style.opacity = "0";
      void this.el.offsetWidth;
    }
    this.el.style.transition = `opacity ${fadeMs}ms ${EASE_IN_SINK}`;
    this.el.style.opacity = "0.90";

    if (!wasLoadingVisible) {
      this.loadingTimer = window.setTimeout(() => {
        this.loadingTimer = null;
        if (this.disposed || !this.pending) return;
        this.el.classList.add("is-loading");
      }, LOADING_PILL_DELAY_MS);
    }
  }

  /** Synchronously lock peak mask right before a scene/skybox/lighting swap. */
  holdMask(peakAlpha = 0.94, label?: string): void {
    if (this.disposed) return;
    this.clearTimers();
    this.pending = false;
    this.holding = true;
    this.el.classList.remove("is-loading");
    if (label) {
      this.labelEl.textContent = label;
    }
    this.el.dataset.state = "holding";
    this.lockPeak(peakAlpha);
  }

  /** Peak-mask the synchronous commit frame, then smoothly reveal on the next frame. */
  commitReveal(label?: string): void {
    if (this.disposed) return;
    this.clearTimers();
    this.pending = false;
    this.holding = false;
    this.el.classList.remove("is-loading");
    if (label) {
      this.labelEl.textContent = label;
    }
    this.lockPeak(0.94);
    this.revealFromCurrent(COMMIT_REVEAL_MS);
  }

  /** Quick visual veil pulse for long-distance exterior jumps (> 22m). */
  pulseMask(peakAlpha = 0.82, fadeOutMs = 210): void {
    if (this.disposed || this.pending) return;
    this.clearTimers();
    this.holding = false;
    this.el.classList.remove("is-loading");
    this.lockPeak(peakAlpha);
    this.revealFromCurrent(fadeOutMs);
  }

  /** Fade curtain back out promptly when a pending load is cancelled or fails. */
  abort(): void {
    if (this.disposed) return;
    if (this.holding) return;
    const wasActive =
      this.pending ||
      this.el.classList.contains("is-visible") ||
      this.el.classList.contains("is-loading");
    this.clearTimers();
    this.pending = false;
    this.el.classList.remove("is-loading");
    if (!wasActive) {
      this.el.dataset.state = "idle";
      return;
    }
    const currentOpacity = parseFloat(window.getComputedStyle(this.el).opacity || "0") || 0;
    if (currentOpacity <= 0.01) {
      this.el.style.transition = "none";
      this.el.style.opacity = "0";
      this.el.classList.remove("is-visible");
      this.el.dataset.state = "idle";
      return;
    }
    const fadeMs = this.prefersReducedMotion() ? REDUCED_MOTION_MS : ABORT_FADE_OUT_MS;
    this.el.dataset.state = "aborting";
    this.el.style.transition = `opacity ${fadeMs}ms ease-out`;
    this.el.style.opacity = "0";
    this.scheduleHide(fadeMs);
  }

  dispose(): void {
    if (this.disposed) return;
    this.disposed = true;
    this.clearTimers();
    this.el.remove();
  }
}
