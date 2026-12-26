import { describe, expect, it } from 'vitest';
import { buildWeb } from './dragonOrb';

describe('the network inside the ring', () => {
  const { points, edges, paths } = buildWeb();
  it('is tied together and stays inside the ring', () => {
    for (const [x, y] of points) expect(Math.hypot(x, y)).toBeLessThan(0.95);
    expect(new Set(edges.map((e) => e.join())).size).toBe(edges.length);
    expect(edges.length).toBeGreaterThan(60);
    expect(edges.length).toBeLessThan(160); // cheap to draw
  });
  it('leads from the heart to every light along its own lines', () => {
    const known = new Set(edges.map(([a, b]) => `${a}-${b}`));
    expect(paths).toHaveLength(11);
    for (const way of paths) {
      expect(way[0]).toBe(0);
      expect(way.length).toBeGreaterThan(2);
      for (let i = 1; i < way.length; i++) expect(known.has(`${Math.min(way[i - 1], way[i])}-${Math.max(way[i - 1], way[i])}`)).toBe(true);
    }
  });
  it('is the same every time', () => expect(buildWeb()).toEqual(buildWeb()));
});
