import { describe, expect, it } from 'vitest';
import sins from '../../../src/ultron/orb_frames/sins.json';
import { MARKS } from './marks';
import type { Beast } from './pet';

describe('the ring marks', () => {
  it.each((sins as { beast: Beast }[]).map((s) => s.beast))('has a clean ring with its lights for the %s', (beast) => {
    const { d, cores } = MARKS[beast];
    expect(d).toMatch(/^M[-\d.LMZ ]+Z$/i);
    expect(d.length).toBeLessThan(9000); // it is drawn twice on the page and turns
    expect(cores.length).toBeGreaterThanOrEqual(11);
    for (const [x, y] of cores) expect(Math.abs(Math.hypot(x - 50, y - 54) - 35)).toBeLessThan(2.5); // on the ring
  });
});
