import { describe, expect, it } from 'vitest';
import { jagged, strikeFrom } from './storm';

describe('lightning', () => {
  it('goes from the sky to its target and stays near the way there', () => {
    const path = jagged([100, 0], [300, 400], 50);
    expect(path[0]).toEqual([100, 0]);
    expect(path[path.length - 1]).toEqual([300, 400]);
    expect(path.length).toBeGreaterThan(30);
    expect(path.length).toBeLessThan(400); // cheap to draw
    for (const [x] of path) expect(x).toBeGreaterThan(-60);
  });
  it('has branches that start on the bolt', () => {
    const [main, ...branches] = strikeFrom([0, 0], [500, 300]);
    expect(branches).toHaveLength(4);
    for (const b of branches) expect(main.path).toContainEqual(b.path[0]);
  });
});
