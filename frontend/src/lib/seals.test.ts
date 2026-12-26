import { describe, expect, it } from 'vitest';
import sins from '../../../src/ultron/orb_frames/sins.json';
import { SEALS, sealAngle } from './seals';

describe('the seven seals', () => {
  it('are seven, and wrath is the crown', () => {
    expect(SEALS).toBe(7);
    expect(sins.map((s) => s.sin)).toEqual(['Envy', 'Greed', 'Sloth', 'Lust', 'Gluttony', 'Pride', 'Wrath']);
    expect(Math.sin(sealAngle(6))).toBeCloseTo(-1);
  });
  it('are drawn from shapes that fit into their circle', () => {
    for (const s of sins) for (const [x, y] of s.shape) expect(Math.max(Math.abs(x), Math.abs(y))).toBeLessThanOrEqual(51);
  });
});
