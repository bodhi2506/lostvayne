import { describe, expect, it } from 'vitest';
import { type Beast, buildBeast } from './beasts';
import { FLOATS, LOOKS, triangulate } from './dragonOrb';
import { ORB_PARAMS } from './orbStates';

describe.each(['dragon', 'serpent', 'fox', 'grizzly', 'goat', 'boar', 'lion'] as Beast[])('the 3D %s', (beast) => {
  const mesh = buildBeast(beast);

  it('is whole triangles of ordinary numbers, light enough for a laptop', () => {
    const corners = mesh.length / FLOATS;
    expect(corners % 3).toBe(0);
    expect(corners).toBeLessThan(90_000);
    expect(mesh.every(Number.isFinite)).toBe(true);
  });

  it('stays inside the picture', () => {
    for (let i = 0; i < mesh.length; i += FLOATS) {
      if (mesh[i + 6] === 0) expect(Math.hypot(mesh[i], mesh[i + 1], mesh[i + 2])).toBeLessThan(1.62);
    }
  });

  it('carries its twelve lights and two eyes', () => {
    const kinds = Array.from({ length: mesh.length / FLOATS }, (_, i) => mesh[i * FLOATS + 9]);
    expect(kinds.filter((k) => k === 1).length).toBeGreaterThanOrEqual(11 * 3 * 6);
    expect(kinds.filter((k) => k === 2).length).toBe(2 * 6);
  });
});

describe('the centre', () => {
  it('has a look for every state', () => {
    expect(Object.keys(LOOKS).sort()).toEqual(Object.keys(ORB_PARAMS).sort());
  });

  it('cuts a notched shape into triangles that fill it exactly', () => {
    const p = [[0, 0], [4, 0], [4, 4], [2, 1], [0, 4]] as const;
    const area = (a: number, b: number, c: number) => Math.abs((p[b][0] - p[a][0]) * (p[c][1] - p[a][1]) - (p[b][1] - p[a][1]) * (p[c][0] - p[a][0])) / 2;
    const t = triangulate(p);
    let sum = 0;
    for (let i = 0; i < t.length; i += 3) sum += area(t[i], t[i + 1], t[i + 2]);
    expect(t.length).toBe(9);
    expect(sum).toBeCloseTo(10);
  });
});
