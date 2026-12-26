/** The building set for the creatures in the centre: triangles, blades, lights and solid shapes along the ring. */
export const TAU = Math.PI * 2;
export const LINKS = 11;
export const FIRST = (27 * Math.PI) / 180;
export const STEP = (27.2 * Math.PI) / 180;
export const TAIL = 10.66;
export const FLOATS = 12; // position 3, normal 3, part / link / flat / kind, uv 2

export type V3 = readonly [number, number, number];
export type V2 = readonly [number, number];
export const add = (a: V3, b: V3, k = 1): V3 => [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k];
export const cross = (a: V3, b: V3): V3 => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
export const unit = (a: V3): V3 => {
  const n = Math.hypot(...a) || 1;
  return [a[0] / n, a[1] / n, a[2] / n];
};
export const onRing = (a: number, r: number, z = 0): V3 => [Math.sin(a) * r, Math.cos(a) * r, z];

// Which skeleton a point follows, and what it is made of.
export const BODY = 0, SKULL = 1, JAW = 2;
export const SKIN = 0, CORE = 1, EYE = 2, HORN = 3;

/** Cut a simple polygon into triangles (ear clipping). */
export function triangulate(p: readonly V2[]): number[] {
  const area = p.reduce((s, [x, y], i) => s + x * p[(i + 1) % p.length][1] - p[(i + 1) % p.length][0] * y, 0);
  const idx = p.map((_, i) => (area > 0 ? i : p.length - 1 - i));
  const side = (a: V2, b: V2, c: V2) => (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
  const out: number[] = [];
  for (let guard = 0; idx.length > 3 && guard < 500; guard++) {
    for (let i = 0; i < idx.length; i++) {
      const [a, b, c] = [idx[(i + idx.length - 1) % idx.length], idx[i], idx[(i + 1) % idx.length]];
      if (side(p[a], p[b], p[c]) <= 0) continue;
      if (idx.some((k) => k !== a && k !== b && k !== c && side(p[a], p[b], p[k]) >= 0 && side(p[b], p[c], p[k]) >= 0 && side(p[c], p[a], p[k]) >= 0)) continue;
      out.push(a, b, c);
      idx.splice(i, 1);
      break;
    }
  }
  return idx.length === 3 ? [...out, ...idx] : out;
}

/** Collects the triangles of one creature. */
export class Clay {
  readonly out: number[] = [];

  vert(p: V3, n: V3, part: number, link: number, flat: number, kind: number, u: number, v: number): void {
    this.out.push(p[0], p[1], p[2], n[0], n[1], n[2], part, link, flat, kind, u, v);
  }

  /** A curved blade: a diamond section along a bend, ending in a point. *n*: how many pieces; tufts of fur need only two. */
  blade(p0: V3, p1: V3, p2: V3, side: V3, thick: V3, part: number, link: number, n = 6): void {
    const ring = (i: number): V3[] => {
      const t = i / n;
      const c = [0, 1, 2].map((k) => (1 - t) ** 2 * p0[k] + 2 * t * (1 - t) * p1[k] + t * t * p2[k]) as unknown as V3;
      const w = (1 - t) ** 0.85;
      return [add(c, side, w), add(c, thick, w), add(c, side, -w), add(c, thick, -w)];
    };
    for (let i = 0; i < n; i++) {
      const [a, b] = [ring(i), ring(i + 1)];
      for (let j = 0; j < 4; j++) {
        const q = [a[j], a[(j + 1) % 4], b[(j + 1) % 4], b[j]];
        const face = unit(cross(add(q[1], q[0], -1), add(q[3], q[0], -1)));
        for (const k of [0, 1, 2, 0, 2, 3]) this.vert(q[k], face, part, link, 1, HORN, (i + (k > 1 ? 1 : 0)) / n, j / 4);
      }
    }
  }

  /** A glowing disc (core or eye) lying on the surface. */
  disc(c: V3, n: V3, r: number, part: number, link: number, kind: number): void {
    const s = unit(cross(n, Math.abs(n[1]) < 0.9 ? [0, 1, 0] : [1, 0, 0]));
    const up = cross(s, n);
    for (const [x, y] of [[-1, -1], [1, -1], [1, 1], [-1, -1], [1, 1], [-1, 1]]) this.vert(add(add(c, s, x * r), up, y * r), n, part, link, 0, kind, x, y);
  }

  /** The body: one tube along the ring, as thick as *thickness* says at each link. */
  body(thickness: (s: number) => number, around = 20, along = 132): void {
    const tube = (i: number, j: number) => {
      const s = -0.9 + ((TAIL + 0.9) * i) / along;
      const phi = (TAU * j) / around;
      const e = onRing(FIRST + STEP * s, 1);
      const n: V3 = [e[0] * Math.cos(phi), e[1] * Math.cos(phi), Math.sin(phi)];
      return { p: add(e, n, thickness(s)), n, s, v: j / around };
    };
    for (let i = 0; i < along; i++)
      for (let j = 0; j < around; j++) {
        const q = [tube(i, j), tube(i + 1, j), tube(i + 1, j + 1), tube(i, j + 1)];
        for (const k of [0, 1, 2, 0, 2, 3]) this.vert(q[k].p, q[k].n, BODY, q[k].s, 0, SKIN, q[k].s, q[k].v);
      }
  }

  /** The twelve lights along the body, for a body that is *w* thick at link *k*. */
  lights(thickness: (s: number) => number, size = 0.66): void {
    for (let k = 0; k < LINKS; k++) {
      const a = FIRST + STEP * k, w = thickness(k), outward = onRing(a, 1);
      for (const way of [-1, 1]) this.disc(onRing(a, 1, way * w * 1.02), [0, 0, way], w * size, BODY, k, CORE);
      this.disc(onRing(a, 1 - w * 1.01), [-outward[0], -outward[1], 0], w * 0.46, BODY, k, CORE);
    }
  }

  /** A flat outline made solid and rounded: skull, jaw, an ear. *z*: how far to the side it sits. *kind*: scales, or smooth bone. */
  solid(shape: readonly V2[], half: number, part: number, z = 0, slices = 12, kind = SKIN): void {
    const u = kind === SKIN ? 3 : 0; // on bone the first number is how near the glowing tip is
    const mid: V2 = [shape.reduce((s, p) => s + p[0], 0) / shape.length, shape.reduce((s, p) => s + p[1], 0) / shape.length];
    const at = (i: number, j: number): V3 => {
      const d = -1 + (2 * i) / slices;
      const k = 0.24 + 0.76 * Math.sqrt(Math.max(0, 1 - d * d * 0.98));
      const p = shape[(j + shape.length) % shape.length];
      return [mid[0] + (p[0] - mid[0]) * (0.3 + 0.7 * k), mid[1] + (p[1] - mid[1]) * k, z + d * half];
    };
    for (let i = 0; i < slices; i++)
      for (let j = 0; j < shape.length; j++) {
        const q = [at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)];
        for (const k of [0, 1, 2, 0, 2, 3]) this.vert(q[k], [0, 0, 1], part, -1, 1, kind, q[k][0] * u, q[k][1] * 1.5);
      }
    const cap = triangulate(shape);
    for (const end of [0, slices]) for (const j of cap) this.vert(at(end, j), [0, 0, end ? 1 : -1], part, -1, 1, kind, at(end, j)[0] * u, at(end, j)[1] * 1.5);
  }

  /** A horn, a tooth or an ear on the head. *flat*: how thick it is compared to its width. */
  horn(a: V3, b: V3, c: V3, w: number, part = SKULL, flat = 0.7, n = 6): void {
    const dir = unit(add(c, a, -1));
    const side = unit(cross(dir, Math.abs(dir[2]) < 0.9 ? [0, 0, 1] : [0, 1, 0]));
    const over = unit(cross(dir, side));
    this.blade(a, b, c, [side[0] * w, side[1] * w, side[2] * w], [over[0] * w * flat, over[1] * w * flat, over[2] * w * flat], part, -1, n);
  }

  /** A round, tapering thing along points: a spiral horn, a tusk, a tongue. *thick*: from 0 at its root to 1 at its end. */
  strand(points: readonly V3[], thick: (t: number) => number, part: number, kind = HORN, sides = 7): void {
    const last = points.length - 1;
    const ring = (i: number): { p: V3; n: V3 }[] => {
      const along = unit(add(points[Math.min(last, i + 1)], points[Math.max(0, i - 1)], -1));
      const s = unit(cross(along, Math.abs(along[1]) < 0.9 ? [0, 1, 0] : [1, 0, 0])), up = cross(s, along), r = thick(i / last);
      return Array.from({ length: sides + 1 }, (_, j) => {
        const f = (TAU * j) / sides, n: V3 = add([s[0] * Math.cos(f), s[1] * Math.cos(f), s[2] * Math.cos(f)], up, Math.sin(f));
        return { p: add(points[i], n, r), n };
      });
    };
    for (let i = 0; i < last; i++) {
      const [a, b] = [ring(i), ring(i + 1)];
      for (let j = 0; j < sides; j++) {
        const q = [a[j], b[j], b[j + 1], a[j + 1]];
        for (const k of [0, 1, 2, 0, 2, 3]) this.vert(q[k].p, q[k].n, part, -1, 0, kind, (i + (k === 1 || k === 2 ? 1 : 0)) / last, j / sides);
      }
    }
  }

  /** Tufts that lie along the body towards its tail. *long* and *lift* may differ from place to place. */
  fur(thickness: (s: number) => number, o: { from?: number; to?: number; step: number; round: number; long: (s: number, up: number) => number; lift: number; wide: number }): void {
    let row = 0;
    for (let s = o.from ?? -0.8; s < (o.to ?? TAIL - 0.35); s += o.step, row++)
      for (let j = 0; j < o.round; j++) {
        const phi = (TAU * (j + (row % 2) / 2)) / o.round, side = Math.sin(phi), up = Math.cos(phi); // up: 1 on its back
        if (Math.abs(side) > 0.8 && Math.abs(s - Math.round(s)) < 0.3) continue; // room for the lights
        const a = FIRST + STEP * s, w = thickness(s), e = onRing(a, 1), n: V3 = [e[0] * up, e[1] * up, side], t: V3 = [Math.cos(a), -Math.sin(a), 0];
        const root = add(e, n, w * 0.86), l = o.long(s, up);
        if (l <= 0) continue;
        const across = cross(t, n);
        this.blade(root, add(add(root, t, l * 0.5), n, l * o.lift * 0.85), add(add(root, t, l), n, l * o.lift), [across[0] * o.wide, across[1] * o.wide, across[2] * o.wide], [n[0] * o.wide * 0.4, n[1] * o.wide * 0.4, n[2] * o.wide * 0.4], BODY, s, 2);
      }
  }

  /** *head*: how much larger everything on the head becomes. */
  done(head = 1): Float32Array {
    const all = Float32Array.from(this.out);
    if (head !== 1) for (let i = 0; i < all.length; i += FLOATS) if (all[i + 6] !== BODY) for (let k = 0; k < 3; k++) all[i + k] *= head;
    return all;
  }
}
