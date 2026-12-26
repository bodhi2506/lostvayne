/**
 * The creatures in the centre: one for each sin, all curled into the same ring, all carrying the same twelve lights. Our own
 * models, made of the building set in mesh.ts. On the head x points forward out of the mouth, y away from the ring, z to the side.
 */
import { BODY, Clay, CORE, EYE, FIRST, HORN, JAW, LINKS, onRing, SKULL, STEP, TAIL, type V2, type V3, unit } from './mesh';
import type { Beast } from './pet';

export type { Beast };
type Thick = (s: number) => number;
const WAYS = [-1, 1] as const;
/** Thinner and thinner from link *from* to the tip of the tail. */
const fade = (s: number, from: number): number => (s <= from ? 1 : Math.max(0.02, 1 - (s - from) / (TAIL - from)));
const turn = (cx: number, cy: number, r: number, n = 9): V2[] => Array.from({ length: n }, (_, i) => [cx + r * Math.cos((i / n) * 2 * Math.PI), cy + r * Math.sin((i / n) * 2 * Math.PI)]);

function dragon(c: Clay): void {
  // -- the body: one tube along the ring, swelling at every link
  const thickness = (s: number) => {
    if (s < 0) return 0.168 + (0.185 - 0.168) * (-s / 0.9);
    const w = (0.168 - 0.0066 * s) * (0.62 + 0.38 * Math.cos(Math.PI * s) ** 2);
    return s <= 10 ? w : w * Math.max(0.02, 1 - (s - 10) / (TAIL - 10));
  };
  c.body(thickness);
  for (let k = 0; k < LINKS; k++) {
    const a = FIRST + STEP * k;
    const w = 0.168 - 0.0066 * k;
    const tangent = unit([Math.cos(a), -Math.sin(a), 0]);
    const wide = (v: number): V3 => [tangent[0] * v, tangent[1] * v, 0];
    const outward = onRing(a, 1);
    c.blade(onRing(a - 0.02, 1 + w * 0.55), onRing(a + 0.01, 1 + w * 1.7), onRing(a + 0.17, 1 + w * 2.45), wide(w * 0.66), [0, 0, w * 0.26], BODY, k);
    if (k < 10) {
      const m = a + STEP / 2, u = w * 0.62;
      c.blade(onRing(m - 0.03, 1 + u * 0.7), onRing(m, 1 + u * 1.5), onRing(m + 0.09, 1 + u * 2.1), wide(u * 0.55), [0, 0, u * 0.24], BODY, k + 0.5);
    }
    c.blade(onRing(a, 1 - w * 0.6), onRing(a + 0.01, 1 - w * 1.3), onRing(a + 0.08, 1 - w * 1.65), wide(w * 0.42), [0, 0, w * 0.2], BODY, k);
    for (const way of [-1, 1]) {
      c.blade(onRing(a + 0.06, 1 + w * 0.72, way * w * 0.5), onRing(a + 0.11, 1 + w * 1.0, way * w * 1.35), onRing(a + 0.24, 1 + w * 1.35, way * w * 1.85), wide(w * 0.36), [outward[0] * w * 0.2, outward[1] * w * 0.2, 0], BODY, k);
      c.disc(onRing(a, 1, way * w * 1.01), [0, 0, way], w * 0.66, BODY, k, CORE);
    }
    c.disc(onRing(a, 1 - w * 1.0), [-outward[0], -outward[1], 0], w * 0.46, BODY, k, CORE);
    c.disc(onRing(a - 0.09, 1 + w * 0.98), onRing(a - 0.09, 1), w * 0.36, BODY, k, CORE);
  }

  // -- the head, in its own flat coordinates: x forward out of the mouth, y away from the ring
  const skull: V2[] = [
    [-0.62, -0.1], [-0.6, 0.15], [-0.5, 0.28], [-0.34, 0.35], [-0.12, 0.38], [0.12, 0.35], [0.36, 0.29], [0.6, 0.28],
    [0.78, 0.26], [0.93, 0.16], [0.94, 0.03], [0.78, 0.0], [0.5, 0.02], [0.24, 0.02], [0.04, -0.1], [-0.2, -0.24],
  ];
  const jaw: V2[] = [[-0.16, 0.06], [0.12, 0.0], [0.46, 0.02], [0.79, 0.03], [0.77, -0.08], [0.54, -0.16], [0.32, -0.18], [0.1, -0.2], [-0.12, -0.18]];
  for (const [shape, half, part] of [[skull, 0.18, SKULL], [jaw, 0.125, JAW]] as const) {
    c.solid(shape, half, part);
  }
  for (const way of [-1, 1]) {
    c.horn([-0.4, 0.22, way * 0.08], [-0.72, 0.3, way * 0.3], [-1.08, 0.68, way * 0.4], 0.095); // the great horns
    c.horn([-0.5, 0.06, way * 0.1], [-0.72, 0.04, way * 0.24], [-0.98, 0.2, way * 0.36], 0.065);
    c.horn([0.02, 0.27, way * 0.13], [-0.12, 0.36, way * 0.19], [-0.34, 0.47, way * 0.22], 0.05); // brow
    c.disc([-0.05, 0.13, way * 0.186], [0, 0, way], 0.125, SKULL, -1, EYE);
    for (const [x, len] of [[0.85, 0.17], [0.72, 0.1], [0.61, 0.085], [0.5, 0.09], [0.4, 0.07], [0.31, 0.06]] as const)
      c.horn([x, 0.04, way * 0.1], [x + 0.015, -len * 0.4, way * 0.105], [x - 0.015, -len, way * 0.1], 0.026);
    for (const [x, len] of [[0.73, 0.13], [0.6, 0.08], [0.48, 0.085], [0.37, 0.07], [0.27, 0.06]] as const)
      c.horn([x, 0.0, way * 0.075], [x + 0.015, len * 0.5, way * 0.085], [x - 0.01, len, way * 0.08], 0.024, JAW);
  }
  c.horn([-0.42, 0.26, 0], [-0.66, 0.36, 0], [-0.9, 0.66, 0], 0.075); // crest
  c.horn([-0.14, 0.32, 0], [-0.3, 0.44, 0], [-0.44, 0.64, 0], 0.06);
  c.horn([0.12, 0.3, 0], [0.04, 0.42, 0], [-0.03, 0.54, 0], 0.045);
  c.horn([0.68, 0.24, 0], [0.7, 0.36, 0], [0.63, 0.48, 0], 0.045); // on the nose
  c.horn([0.42, -0.14, 0], [0.42, -0.24, 0], [0.3, -0.36, 0], 0.05, JAW); // chin
  c.horn([0.0, -0.15, 0], [-0.02, -0.26, 0], [-0.14, -0.38, 0], 0.05, JAW);
}

/** Envy: smooth, slender, a frill that opens behind its head, two long fangs and a split tongue. */
function serpent(c: Clay): void {
  const thick: Thick = (s) => 0.152 * (1 + 0.05 * Math.cos(Math.PI * 2 * s)) * fade(s, 4.2);
  c.body(thick, 22, 150);
  c.lights((s) => Math.max(0.05, thick(s)));
  for (let s = -0.6; s < 9.6; s += 0.34) {
    const a = FIRST + STEP * s, w = thick(s), t: V3 = [Math.cos(a) * w * 0.5, -Math.sin(a) * w * 0.5, 0];
    c.blade(onRing(a - 0.02, 1 + w * 0.8), onRing(a + 0.02, 1 + w * 1.25), onRing(a + 0.09, 1 + w * 1.5), t, [0, 0, w * 0.16], BODY, s, 3);
  }
  c.solid([[-0.6, -0.08], [-0.54, 0.13], [-0.34, 0.25], [-0.02, 0.27], [0.3, 0.22], [0.6, 0.17], [0.84, 0.09], [0.88, -0.01], [0.7, -0.04], [0.3, -0.05], [0, -0.1], [-0.3, -0.16]], 0.27, SKULL);
  c.solid([[-0.16, 0.05], [0.2, 0.0], [0.6, 0.01], [0.78, 0.0], [0.74, -0.07], [0.4, -0.13], [0.05, -0.15], [-0.14, -0.12]], 0.2, JAW);
  for (const w of WAYS) {
    for (let i = 0; i < 8; i++) {
      const wide = 0.72 * Math.sin(((i + 1.2) / 9.4) * Math.PI) ** 0.7, x = -0.3 - i * 0.115;
      c.horn([x, 0.02, w * 0.1], [x - 0.02, 0.1, w * wide * 0.62], [x - 0.13, 0.02, w * wide], 0.085, SKULL, 0.3, 4);
    }
    c.disc([0.22, 0.13, w * 0.262], [0.12, 0.15, w], 0.105, SKULL, -1, EYE);
    c.horn([0.02, 0.24, w * 0.16], [0.22, 0.33, w * 0.22], [0.46, 0.26, w * 0.24], 0.05); // a stern brow
    c.horn([0.68, 0.02, w * 0.12], [0.72, -0.16, w * 0.125], [0.6, -0.36, w * 0.115], 0.042, SKULL, 0.9);
    c.horn([0.6, 0.0, w * 0.1], [0.62, 0.06, w * 0.1], [0.58, 0.14, w * 0.1], 0.022, JAW);
    c.strand([[0.5, -0.02, 0], [0.8, -0.03, 0], [1.04, 0.02, 0], [1.18, 0.0, w * 0.04], [1.32, 0.05, w * 0.1]], (t) => 0.024 * (1 - t * 0.85), JAW);
  }
}

/** Greed: a pointed snout, tall ears, cheeks of fur, and a tail as thick as its body. */
function fox(c: Clay): void {
  const thick: Thick = (s) => {
    if (s < 4.6) return 0.148 - 0.0055 * Math.max(0, s);
    const t = (s - 4.6) / (TAIL - 4.6);
    return (0.122 + 0.10 * Math.sin(Math.PI * Math.min(1, t * 1.1)) ** 1.4) * (t < 0.7 ? 1 : Math.max(0.03, 1 - ((t - 0.7) / 0.3) ** 1.6));
  };
  c.body(thick);
  c.lights((s) => thick(s) * 1.2);
  c.fur(thick, { step: 0.36, round: 11, long: (s, up) => (s < 4.4 ? 0.13 + 0.05 * Math.max(0, up) : 0.26), lift: 0.34, wide: 0.042 });
  c.solid([[-0.52, -0.12], [-0.55, 0.1], [-0.44, 0.27], [-0.2, 0.34], [0.04, 0.3], [0.24, 0.19], [0.56, 0.11], [0.9, 0.075], [0.98, 0.02], [0.92, -0.035], [0.6, -0.03], [0.3, -0.04], [0.04, -0.13], [-0.24, -0.22]], 0.19, SKULL, 0, 12, HORN);
  c.solid([[-0.14, 0.03], [0.2, 0.0], [0.55, 0.01], [0.8, 0.015], [0.77, -0.04], [0.45, -0.09], [0.1, -0.15], [-0.12, -0.14]], 0.1, JAW, 0, 12, HORN);
  for (const w of WAYS) {
    c.solid([[-0.42, 0.16], [-0.06, 0.24], [-0.16, 0.5], [-0.34, 0.86]], 0.05, SKULL, w * 0.17, 5, HORN);
    c.horn([-0.2, 0.3, w * 0.22], [-0.24, 0.5, w * 0.25], [-0.31, 0.74, w * 0.23], 0.07, SKULL, 0.25);
    for (const [x, y, l] of [[-0.2, 0.0, 0.42], [-0.12, -0.08, 0.4], [-0.02, -0.13, 0.34], [-0.34, 0.1, 0.34]] as const) c.horn([x, y, w * 0.15], [x - l * 0.4, y - 0.05, w * 0.32], [x - l, y - 0.16, w * 0.38], 0.075, SKULL, 0.4, 4);
    c.disc([0.1, 0.1, w * 0.196], [0.3, 0.2, w], 0.1, SKULL, -1, EYE);
    c.horn([0.0, 0.2, w * 0.13], [0.16, 0.27, w * 0.16], [0.34, 0.2, w * 0.15], 0.032);
    for (const [x, l] of [[0.84, 0.12], [0.7, 0.06], [0.58, 0.06], [0.46, 0.05]] as const) c.horn([x, 0, w * 0.055], [x + 0.01, -l * 0.4, w * 0.06], [x - 0.01, -l, w * 0.055], 0.02);
    for (const [x, l] of [[0.74, 0.09], [0.6, 0.05], [0.48, 0.05]] as const) c.horn([x, 0, w * 0.05], [x + 0.01, l * 0.5, w * 0.055], [x, l, w * 0.05], 0.018, JAW);
  }
}

/** Sloth: heavy, blunt and round-eared, with claws that hold on to the ring. */
function grizzly(c: Clay): void {
  const thick: Thick = (s) => 0.196 * (1 + 0.05 * Math.sin(s * 2.1)) * (s < 8.2 ? 1 : Math.max(0.04, 1 - ((s - 8.2) / (TAIL - 8.2)) ** 1.5));
  c.body(thick, 22);
  c.lights((s) => thick(s) * 1.16, 0.56);
  c.fur(thick, { step: 0.33, round: 13, long: (s, up) => (0.17 + 0.07 * Math.max(0, up)) * (s > 9 ? 0.7 : 1), lift: 0.5, wide: 0.046 });
  c.solid([[-0.58, -0.17], [-0.63, 0.1], [-0.54, 0.32], [-0.3, 0.43], [-0.02, 0.42], [0.18, 0.33], [0.32, 0.19], [0.62, 0.17], [0.8, 0.11], [0.84, -0.02], [0.72, -0.08], [0.34, -0.07], [0, -0.17], [-0.28, -0.27]], 0.27, SKULL, 0, 12, HORN);
  c.solid([[0.62, 0.17], [0.8, 0.2], [0.88, 0.1], [0.8, 0.03], [0.64, 0.05]], 0.1, SKULL, 0, 12, HORN); // the nose
  c.solid([[-0.14, 0.01], [0.2, -0.03], [0.58, -0.02], [0.68, -0.09], [0.52, -0.2], [0.12, -0.25], [-0.12, -0.2]], 0.17, JAW, 0, 12, HORN);
  for (const w of WAYS) {
    c.solid(turn(-0.32, 0.5, 0.18), 0.05, SKULL, w * 0.21, 4, HORN);
    for (let i = 0; i < 9; i++) c.horn([-0.4 + (i % 3) * 0.09, 0.26 - i * 0.065, w * 0.22], [-0.52 + (i % 3) * 0.05, 0.22 - i * 0.085, w * 0.33], [-0.66 + (i % 3) * 0.05, 0.14 - i * 0.11, w * 0.35], 0.09, SKULL, 0.5, 3);
    c.disc([0.12, 0.13, w * 0.278], [0.25, 0.25, w], 0.075, SKULL, -1, EYE);
    c.horn([-0.02, 0.3, w * 0.18], [0.16, 0.35, w * 0.22], [0.34, 0.24, w * 0.2], 0.05);
    c.horn([0.66, -0.03, w * 0.12], [0.7, -0.14, w * 0.13], [0.66, -0.27, w * 0.12], 0.045, SKULL, 0.9);
    c.horn([0.56, -0.05, w * 0.1], [0.6, 0.06, w * 0.115], [0.57, 0.17, w * 0.11], 0.04, JAW, 0.9);
    for (const [x, l] of [[0.52, 0.07], [0.42, 0.07], [0.32, 0.06]] as const) c.horn([x, -0.04, w * 0.12], [x, -0.04 - l / 2, w * 0.125], [x, -0.04 - l, w * 0.12], 0.026);
    for (let i = 0; i < 4; i++) { // two paws around the ring
      for (const link of [1.27, 5.27]) {
        const a = FIRST + STEP * (link + i * 0.15), r = thick(link);
        c.blade(onRing(a, 1 - r * 0.2, w * r * 1.1), onRing(a + 0.015, 1 - r * 1.1, w * r * 1.35), onRing(a + 0.03, 1 - r * 1.75, w * r * 0.5), [Math.cos(a) * 0.026, -Math.sin(a) * 0.026, 0], [0, 0, 0.03], BODY, link, 5);
      }
    }
  }
}

/** Lust: a long, calm face between two great spiral horns, a beard, and wool in small curls. */
function goat(c: Clay): void {
  const thick: Thick = (s) => 0.142 * (1 + 0.04 * Math.cos(Math.PI * 2 * s)) * (s < 8.6 ? 1 - 0.018 * Math.max(0, s) : (1 - 0.018 * 8.6) * Math.max(0.03, 1 - ((s - 8.6) / (TAIL - 8.6)) ** 1.3));
  c.body(thick);
  c.lights((s) => thick(s) * 1.2);
  c.fur(thick, { step: 0.3, round: 11, long: (s) => (s > 9 ? 0.2 : 0.1), lift: 0.95, wide: 0.044 });
  c.solid([[-0.5, -0.14], [-0.54, 0.1], [-0.42, 0.27], [-0.14, 0.32], [0.16, 0.25], [0.5, 0.15], [0.8, 0.08], [0.92, -0.01], [0.88, -0.1], [0.7, -0.11], [0.36, -0.08], [0.04, -0.15], [-0.24, -0.23]], 0.17, SKULL, 0, 12, HORN);
  c.solid([[-0.14, 0.02], [0.2, -0.02], [0.55, -0.03], [0.78, -0.03], [0.76, -0.1], [0.45, -0.13], [0.1, -0.18], [-0.12, -0.16]], 0.1, JAW, 0, 12, HORN);
  for (const w of WAYS) {
    const horn: V3[] = Array.from({ length: 34 }, (_, i) => {
      const t = i / 33, f = 0.62 + t * 7.4, r = 0.46 * (1 - t * 0.62); // one and a quarter turns, drawing in and to the side
      return [-0.44 + Math.cos(f) * r, 0.24 + Math.sin(f) * r * 1.02, w * (0.13 + 0.36 * t)];
    });
    c.strand(horn, (t) => (0.112 * (1 - t * 0.86)) * (1 + 0.13 * Math.sin(t * 70)), SKULL, HORN, 9);
    c.horn([-0.3, 0.06, w * 0.15], [-0.42, 0.02, w * 0.36], [-0.5, -0.14, w * 0.54], 0.1, SKULL, 0.28);
    c.disc([0.06, 0.08, w * 0.176], [0.15, 0.12, w], 0.098, SKULL, -1, EYE);
    c.horn([-0.06, 0.22, w * 0.12], [0.1, 0.28, w * 0.15], [0.28, 0.21, w * 0.14], 0.032);
    for (const [x, l] of [[0.36, 0.34], [0.26, 0.42], [0.16, 0.36]] as const) c.horn([x, -0.13, w * 0.05], [x - 0.02, -0.13 - l * 0.5, w * 0.08], [x - 0.16, -0.13 - l, w * 0.03], 0.055, JAW, 0.5, 4);
  }
  c.horn([0.3, -0.13, 0], [0.27, -0.38, 0], [0.1, -0.64, 0], 0.065, JAW, 0.5, 4);
  for (let i = 0; i < 5; i++) c.horn([-0.2 - i * 0.07, 0.3, 0], [-0.24 - i * 0.07, 0.42, 0], [-0.36 - i * 0.07, 0.48, 0], 0.05, SKULL, 0.6, 3);
}

/** Gluttony: a wall of a head with four tusks, and bristles that stand up along its back. */
function boar(c: Clay): void {
  const thick: Thick = (s) => (s < 7 ? 0.19 - 0.006 * Math.max(0, s) : 0.148 * Math.max(0.09, 1 - ((s - 7) / 2.4) ** 1.2 * 0.8)) * (s > 10 ? fade(s, 10) : 1);
  c.body(thick, 22);
  c.lights((s) => Math.max(0.06, thick(s) * 1.1), 0.58);
  c.fur(thick, { to: 8.6, step: 0.36, round: 11, long: () => 0.12, lift: 0.3, wide: 0.04 });
  for (let s = -0.8; s < 8.2; s += 0.2) {
    const a = FIRST + STEP * s, w = thick(s), l = 0.36 - 0.03 * Math.max(0, s), lean = (Math.round(s * 5) % 3) - 1;
    c.blade(onRing(a, 1 + w * 0.7, lean * 0.02), onRing(a + 0.03, 1 + w + l * 0.55, lean * 0.05), onRing(a + 0.12, 1 + w + l, lean * 0.09), [Math.cos(a) * 0.036, -Math.sin(a) * 0.036, 0], [0, 0, 0.02], BODY, s, 3);
  }
  for (let i = 0; i < 9; i++) c.blade(onRing(FIRST + STEP * 10, 1, 0), onRing(FIRST + STEP * 10.2, 1 + Math.cos(i * 0.7) * 0.05, Math.sin(i * 0.7) * 0.05), onRing(FIRST + STEP * (10.45 + (i % 3) * 0.06), 1 + Math.cos(i * 0.7) * 0.1, Math.sin(i * 0.7) * 0.1), [0.02, 0.02, 0], [0, 0, 0.02], BODY, 10, 3);
  c.solid([[-0.6, -0.18], [-0.65, 0.12], [-0.5, 0.35], [-0.2, 0.41], [0.08, 0.32], [0.38, 0.2], [0.7, 0.16], [0.9, 0.15], [0.92, -0.08], [0.76, -0.11], [0.36, -0.09], [0, -0.19], [-0.28, -0.28]], 0.23, SKULL, 0, 12, HORN);
  c.solid([[0.86, 0.2], [0.97, 0.22], [1.0, 0.04], [0.98, -0.12], [0.87, -0.12]], 0.155, SKULL, 0, 8, HORN); // the disc of its nose
  c.solid([[-0.14, 0.0], [0.2, -0.04], [0.55, -0.05], [0.78, -0.05], [0.74, -0.15], [0.45, -0.2], [0.1, -0.26], [-0.12, -0.22]], 0.15, JAW, 0, 12, HORN);
  for (const w of WAYS) {
    c.strand([[0.52, -0.1, w * 0.13], [0.62, -0.08, w * 0.24], [0.72, 0.04, w * 0.31], [0.73, 0.2, w * 0.33], [0.64, 0.37, w * 0.31], [0.5, 0.48, w * 0.27]], (t) => 0.062 * (1 - t) ** 0.7 + 0.002, JAW, HORN, 8);
    c.strand([[0.4, -0.05, w * 0.17], [0.44, -0.02, w * 0.26], [0.47, 0.08, w * 0.3], [0.43, 0.2, w * 0.31]], (t) => 0.042 * (1 - t) ** 0.7 + 0.002, SKULL, HORN, 7);
    c.solid([[-0.42, 0.24], [-0.12, 0.33], [-0.3, 0.5], [-0.56, 0.68]], 0.045, SKULL, w * 0.2, 5, HORN);
    c.disc([0.08, 0.11, w * 0.238], [0.22, 0.2, w], 0.08, SKULL, -1, EYE);
    c.horn([-0.08, 0.27, w * 0.16], [0.08, 0.34, w * 0.2], [0.28, 0.22, w * 0.19], 0.048);
    for (let i = 0; i < 5; i++) c.horn([-0.4 + i * 0.05, 0.12 - i * 0.08, w * 0.19], [-0.6, 0.08 - i * 0.09, w * 0.32], [-0.82, 0.02 - i * 0.1, w * 0.35], 0.07, SKULL, 0.4, 3);
  }
  for (let i = 0; i < 7; i++) c.horn([0.1 - i * 0.1, 0.34 + (i > 2 ? 0.03 : 0), 0], [0.04 - i * 0.1, 0.52, 0], [-0.12 - i * 0.1, 0.68 + i * 0.02, 0], 0.045, SKULL, 0.5, 4);
}

/** Pride: a crown of a mane that covers half the ring, and a thin tail that ends in a flame of hair. */
function lion(c: Clay): void {
  const thick: Thick = (s) => (s < 4 ? 0.166 - 0.004 * Math.max(0, s) : s < 7.4 ? 0.15 - 0.03 * (s - 4) : 0.048) * (s > 10 ? fade(s, 10) : 1);
  c.body(thick, 20);
  c.lights((s) => Math.max(0.062, thick(s) * 1.1));
  c.fur(thick, { to: 6.4, step: 0.4, round: 10, long: (s) => (s < 0.8 ? 0.3 : 0.12), lift: 0.25, wide: 0.042 });
  for (let i = 0; i < 26; i++) { // the tuft
    const f = i * 2.4, s = 9.1 + (i % 6) * 0.13, a = FIRST + STEP * s, out = 0.05 + 0.09 * ((i * 7) % 5) / 5;
    c.blade(onRing(a, 1), onRing(a + 0.17, 1 + Math.cos(f) * out * 1.3, Math.sin(f) * out * 1.3), onRing(a + 0.42, 1 + Math.cos(f) * out, Math.sin(f) * out), [0.03 * Math.cos(a), -0.03 * Math.sin(a), 0.01], [0, 0.01, 0.024], BODY, 9.6, 4);
  }
  c.solid([[-0.5, -0.18], [-0.55, 0.12], [-0.42, 0.31], [-0.16, 0.38], [0.1, 0.35], [0.26, 0.26], [0.54, 0.23], [0.74, 0.17], [0.8, 0.02], [0.72, -0.08], [0.32, -0.07], [0, -0.17], [-0.26, -0.25]], 0.22, SKULL, 0, 12, HORN);
  c.solid([[0.56, 0.23], [0.72, 0.25], [0.83, 0.16], [0.76, 0.08], [0.6, 0.12]], 0.09, SKULL, 0, 12, HORN);
  c.solid([[-0.14, 0.01], [0.2, -0.03], [0.56, -0.03], [0.68, -0.08], [0.6, -0.2], [0.4, -0.23], [0.1, -0.24], [-0.12, -0.2]], 0.15, JAW, 0, 12, HORN);
  for (let r = 0; r < 4; r++) {
    const n = 15 + r * 2;
    for (let j = 0; j < n; j++) {
      const f = ((j + (r % 2) / 2) / n) * 2 * Math.PI, y = Math.cos(f), z = Math.sin(f), l = (0.42 + 0.13 * r) * (y < -0.5 ? 0.8 : 1) * (0.9 + 0.2 * ((j * 5 + r) % 3) / 2), x = 0.0 - 0.17 * r;
      const root: V3 = [x, 0.06 + y * 0.27, z * 0.2], dir = unit([-0.5 - 0.16 * r, y, z * 0.95]);
      c.horn(root, [root[0] + dir[0] * l * 0.35, root[1] + dir[1] * l * 0.6, root[2] + dir[2] * l * 0.6], [root[0] + dir[0] * l * 1.1, root[1] + dir[1] * l, root[2] + dir[2] * l], 0.085, SKULL, 0.42, 4);
    }
  }
  for (const w of WAYS) {
    c.solid(turn(-0.12, 0.46, 0.13), 0.045, SKULL, w * 0.2, 4, HORN);
    c.disc([0.12, 0.12, w * 0.228], [0.3, 0.2, w], 0.088, SKULL, -1, EYE);
    c.horn([0.0, 0.28, w * 0.15], [0.17, 0.34, w * 0.19], [0.36, 0.24, w * 0.17], 0.045);
    c.horn([0.64, -0.02, w * 0.11], [0.68, -0.14, w * 0.12], [0.64, -0.27, w * 0.11], 0.042, SKULL, 0.9);
    c.horn([0.55, -0.04, w * 0.09], [0.59, 0.05, w * 0.1], [0.56, 0.16, w * 0.095], 0.036, JAW, 0.9);
    for (const [x, l] of [[0.5, 0.07], [0.4, 0.06], [0.31, 0.06]] as const) c.horn([x, -0.03, w * 0.11], [x, -0.03 - l / 2, w * 0.115], [x, -0.03 - l, w * 0.11], 0.024);
    c.horn([0.5, -0.18, w * 0.05], [0.44, -0.34, w * 0.07], [0.3, -0.48, w * 0.04], 0.06, JAW, 0.5, 4);
  }
}

const MODELS: Record<Beast, (c: Clay) => void> = { dragon, serpent, fox, grizzly, goat, boar, lion };

/** Animals have larger heads than a dragon, or nobody would know them at this size. */
const HEADS: Record<Beast, number> = { dragon: 1, serpent: 1.14, fox: 1.24, grizzly: 1.2, goat: 1.24, boar: 1.18, lion: 1.12 };

/** The whole creature as plain triangles. */
export function buildBeast(beast: Beast): Float32Array {
  const c = new Clay();
  MODELS[beast](c);
  return c.done(HEADS[beast]);
}
