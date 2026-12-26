/** What the user chose for the world around the dragon. It is kept with the other settings of the page, on this PC. */
export type Look = {
  hero: 'mode' | 'calm' | 'battle' | 'none'; // mode: calm, and the battle form in Wrath and while it thinks
  world: 'kingdom' | 'sky' | 'plain';
  night: 'violet' | 'crimson' | 'ocean' | 'forest' | 'gold' | 'mode';
  storm: 'full' | 'gentle' | 'off';
  dragon: number; // size, in percent
  letters: boolean;
  words: string; // the big letters behind the dragon, separated by commas; '' = our own
  text: 100 | 112 | 125;
  pet: boolean; // the little companion on the sword
};

export const LOOK: Look = { hero: 'mode', world: 'kingdom', night: 'violet', storm: 'full', dragon: 100, letters: true, words: '', text: 100, pet: true };
export const SIZE = { min: 60, max: 110 };
const HEROES = ['mode', 'calm', 'battle', 'none'] as const, WORLDS = ['kingdom', 'sky', 'plain'] as const, STORMS = ['full', 'gentle', 'off'] as const, TEXTS = [100, 112, 125] as const;

/** How far the violet of the paintings is turned on the colour wheel, in degrees. */
export const NIGHTS: Record<Look['night'], { name: string; turn: number }> = {
  violet: { name: 'Violet', turn: 0 }, crimson: { name: 'Crimson', turn: 80 }, ocean: { name: 'Ocean', turn: -60 },
  forest: { name: 'Forest', turn: -125 }, gold: { name: 'Gold', turn: 125 }, mode: { name: 'The colour of the mode', turn: 0 },
};

export const READY: { name: string; about: string; look: Partial<Look> }[] = [
  { name: 'The Captain', about: 'As it came', look: {} },
  { name: 'Hellblaze', about: 'Battle form, burning night', look: { hero: 'battle', night: 'crimson' } },
  { name: 'Deep Sea', about: 'Calm and blue', look: { hero: 'calm', world: 'sky', night: 'ocean', storm: 'gentle' } },
  { name: 'Wild Forest', about: 'Green and quiet', look: { hero: 'calm', night: 'forest', storm: 'gentle' } },
  { name: 'Royal Gold', about: 'For Pride and Greed', look: { night: 'gold' } },
  { name: 'Only the Dragon', about: 'Lightest for this PC', look: { hero: 'none', world: 'plain', storm: 'off', letters: false, dragon: 110 } },
];

const one = <T,>(all: readonly T[], v: unknown, fallback: T): T => (all.includes(v as T) ? (v as T) : fallback);

/** Saved settings may be old or broken: only what makes sense is taken over. */
export function cleanLook(saved: unknown): Look {
  const s = (saved && typeof saved === 'object' ? saved : {}) as Partial<Look>;
  const size = Number(s.dragon);
  return {
    hero: one(HEROES, s.hero, LOOK.hero), world: one(WORLDS, s.world, LOOK.world), storm: one(STORMS, s.storm, LOOK.storm), text: one(TEXTS, s.text, LOOK.text),
    night: one(Object.keys(NIGHTS) as Look['night'][], s.night, LOOK.night),
    dragon: Number.isFinite(size) && size > 0 ? Math.min(SIZE.max, Math.max(SIZE.min, Math.round(size))) : LOOK.dragon,
    pet: typeof s.pet === 'boolean' ? s.pet : LOOK.pet,
    letters: typeof s.letters === 'boolean' ? s.letters : LOOK.letters, words: typeof s.words === 'string' ? s.words.slice(0, 80) : '',
  };
}

const OURS = ['WRATH', 'LOSTVAYNE', 'FULL COUNTER', 'DRAGON'];

/** The words of one line, repeated until the line is long enough to slide without a gap. */
export function wordsOf(words: string): string[] {
  const own = words.split(',').map((w) => w.trim().slice(0, 18).toUpperCase()).filter(Boolean).slice(0, 6), base = own.length ? own : OURS, line = [...base];
  while (line.join('').length < 30 || line.length % 2) line.push(...base);
  return line;
}

export function hueOf(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255), top = Math.max(r, g, b), d = top - Math.min(r, g, b);
  if (!d) return 270;
  const h = top === r ? ((g - b) / d) % 6 : top === g ? (b - r) / d + 2 : (r - g) / d + 4;
  return (h * 60 + 360) % 360;
}

/** In steps of ten degrees, so that dragging a colour does not paint a new sky for every pixel. */
export function turnOf(night: Look['night'], accent: string): number {
  if (night !== 'mode') return NIGHTS[night].turn;
  const turn = Math.round((hueOf(accent) - 270) / 10) * 10;
  return turn <= -180 ? turn + 360 : turn;
}

/** The matrix that turns every colour by *turn* degrees, column by column, as WebGL wants it (the numbers of CSS hue-rotate). */
export function hueMatrix(turn: number): number[] {
  const c = Math.cos((turn * Math.PI) / 180), s = Math.sin((turn * Math.PI) / 180);
  return [
    0.213 + c * 0.787 - s * 0.213, 0.213 - c * 0.213 + s * 0.143, 0.213 - c * 0.213 - s * 0.787,
    0.715 - c * 0.715 - s * 0.715, 0.715 + c * 0.285 + s * 0.14, 0.715 - c * 0.715 + s * 0.715,
    0.072 - c * 0.072 + s * 0.928, 0.072 - c * 0.072 - s * 0.283, 0.072 + c * 0.928 + s * 0.072,
  ];
}

/**
 * Gives everything violet in a picture (rgba bytes) the new colour: the night, the wings and the light on the edges.
 * Skin, hair, steel and the red mark keep theirs. Blue and pink shades move closer together, so that gold has no green edge.
 */
export function turnViolet(px: Uint8ClampedArray, turn: number): void {
  for (let i = 0; i < px.length; i += 4) {
    const r = px[i], g = px[i + 1], b = px[i + 2];
    if (b <= g || !px[i + 3]) continue; // violet always has more blue than green
    const top = Math.max(r, b), d = top - Math.min(r, g), hue = top === b ? 240 + (60 * (r - g)) / d : 360 - (60 * (b - g)) / d;
    const share = Math.min(1, (58 - Math.abs(hue - 272)) / 14);
    if (share <= 0) continue;
    const h = (((270 + turn + (hue - 272) * 0.4) % 360) + 360) / 60;
    for (let k = 0; k < 3; k++) {
      const n = (5 - 2 * k + h) % 6, was = px[i + k];
      px[i + k] = was + share * (top - d * Math.max(0, Math.min(n, 4 - n, 1)) - was);
    }
  }
}

/** A colour of the violet paintings after the turn, as "r, g, b". */
export function tone(turn: number, hue: number, s: number, l: number): string {
  const h = (((hue + turn) % 360) + 360) % 360, a = s * Math.min(l, 1 - l);
  return [0, 8, 4].map((n) => { const k = (n + h / 30) % 12; return Math.round(255 * (l - a * Math.max(-1, Math.min(k - 3, 9 - k, 1)))); }).join(', ');
}

export const readyOf = (look: Look): string | undefined =>
  READY.find((r) => { const want = { ...LOOK, ...r.look, text: look.text, words: look.words }; return (Object.keys(LOOK) as (keyof Look)[]).every((k) => want[k] === look[k]); })?.name;

/** Something new, but never a page with nothing on it, and the size of the text stays. */
export function surprise(now: Look, rand: () => number = Math.random): Look {
  const pick = <T,>(all: readonly T[]): T => all[Math.min(all.length - 1, Math.floor(rand() * all.length))];
  const nights = (Object.keys(NIGHTS) as Look['night'][]).filter((n) => n !== now.night);
  return { ...now, hero: pick(['mode', 'calm', 'battle'] as const), world: pick(['kingdom', 'kingdom', 'sky'] as const), night: pick(nights), storm: pick(['full', 'gentle'] as const), dragon: 80 + 5 * Math.floor(rand() * 7), letters: rand() < 0.75 };
}
