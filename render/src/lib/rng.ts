/**
 * Seeded deterministic RNG.
 *
 * Non-negotiable for this project: paper grain, stroke jitter, torn edges and
 * parallax placement must be identical across renders. The optimize loop
 * re-renders the same storyboard many times and compares frames -- if the
 * noise moved between rounds, the score would be measuring noise.
 */

/** mulberry32 -- small, fast, good enough for visual jitter. */
export function makeRng(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Stable 32-bit hash of a string, so ids can seed geometry. */
export function hashString(s: string): number {
  let h = 2166136261 >>> 0;
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return h >>> 0;
}

/** Compose seeds so scene 3 / element 2 is stable regardless of siblings. */
export function seedFor(...parts: Array<number | string>): number {
  let h = 2166136261 >>> 0;
  for (const p of parts) {
    const n = typeof p === "number" ? p >>> 0 : hashString(p);
    h = (Math.imul(h ^ n, 16777619) >>> 0);
  }
  return h >>> 0;
}
