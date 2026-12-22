const STORAGE_KEY = "lsmxh_v3_shared_memory_v1";

/**
 * Minimal localStorage JSON key-value bridge between Group A and Group B.
 * Keeps A & B zero-coupled without pre-defining speculative future schemas.
 */
export class MemoryBridge {
  private cache: Record<string, unknown>;

  constructor() {
    this.cache = this.load();
  }

  get<T>(key: string, fallback: T): T {
    return key in this.cache ? (this.cache[key] as T) : fallback;
  }

  set<T>(key: string, value: T): void {
    this.cache[key] = value;
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(this.cache));
    } catch {
      // ignore storage quota errors
    }
  }

  clear(): void {
    this.cache = {};
    try {
      window.localStorage.removeItem(STORAGE_KEY);
    } catch {
      // ignore
    }
  }

  private load(): Record<string, unknown> {
    try {
      const raw = window.localStorage.getItem(STORAGE_KEY);
      if (!raw) return {};
      const parsed = JSON.parse(raw);
      return parsed && typeof parsed === "object" && !Array.isArray(parsed)
        ? (parsed as Record<string, unknown>)
        : {};
    } catch {
      return {};
    }
  }
}
