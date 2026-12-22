export interface SharedPianoRecording {
  readonly id: string;
  readonly title: string;
  /** Compact [offsetMs, midi, durationMs, velocity0to100] tuples */
  readonly notes: ReadonlyArray<readonly [number, number, number, number]>;
  readonly createdAt: number;
}

export interface V3SharedMemory {
  readonly version: 1;
  /** Group A -> B: unlocked "One More Try" finale music-box song */
  oneMoreTryCompleted: boolean;
  oneMoreTryMelody: SharedPianoRecording | null;
  /** Group A -> B: toggleable keepsakes visible in Free Campus */
  showGraduationKeepsakes: boolean;
  /** Group A -> B: non-identifying procedural/canvas poster captions */
  graduationPhotoCaptions: string[];
  /** Group B -> A: free-roam achievements & personal notes */
  basketballBestScore: number;
  basketballTotalMakes: number;
  pianoSongsPlayed: number;
  pianoRecordings: SharedPianoRecording[];
  blackboardNote: string;
}

const STORAGE_KEY = "lsmxh_v3_shared_memory_v1";
const MAX_JSON_BYTES = 96 * 1024;

function defaultMemory(): V3SharedMemory {
  return {
    version: 1,
    oneMoreTryCompleted: false,
    oneMoreTryMelody: null,
    showGraduationKeepsakes: true,
    graduationPhotoCaptions: [],
    basketballBestScore: 0,
    basketballTotalMakes: 0,
    pianoSongsPlayed: 0,
    pianoRecordings: [],
    blackboardNote: "",
  };
}

/**
 * Thin, privacy-safe JSON bridge connecting Group A (One More Try) and Group B (Free Campus)
 * without any cross-group code imports. Never touches `lsmxh_campus_checkins_v1`.
 */
export class MemoryBridge {
  private state: V3SharedMemory;

  constructor() {
    this.state = this.load();
  }

  read(): Readonly<V3SharedMemory> {
    return this.state;
  }

  update(mutator: (draft: V3SharedMemory) => void): Readonly<V3SharedMemory> {
    const next: V3SharedMemory = {
      ...this.state,
      graduationPhotoCaptions: [...this.state.graduationPhotoCaptions],
      pianoRecordings: [...this.state.pianoRecordings],
    };
    mutator(next);
    this.state = next;
    this.save();
    return this.state;
  }

  reset(): void {
    this.state = defaultMemory();
    try {
      window.localStorage.removeItem(STORAGE_KEY);
    } catch {
      // ignore storage errors
    }
  }

  private load(): V3SharedMemory {
    try {
      const raw = window.localStorage.getItem(STORAGE_KEY);
      if (!raw) return defaultMemory();
      const parsed = JSON.parse(raw) as Partial<V3SharedMemory>;
      if (!parsed || parsed.version !== 1) return defaultMemory();
      return {
        ...defaultMemory(),
        ...parsed,
        version: 1,
        graduationPhotoCaptions: Array.isArray(parsed.graduationPhotoCaptions)
          ? parsed.graduationPhotoCaptions.slice(0, 6).map((s) => String(s).slice(0, 64))
          : [],
        pianoRecordings: Array.isArray(parsed.pianoRecordings)
          ? parsed.pianoRecordings.slice(0, 5)
          : [],
      };
    } catch {
      return defaultMemory();
    }
  }

  private save(): void {
    try {
      const json = JSON.stringify(this.state);
      if (json.length > MAX_JSON_BYTES) return;
      window.localStorage.setItem(STORAGE_KEY, json);
    } catch {
      // ignore storage quota errors
    }
  }
}
