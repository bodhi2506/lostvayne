import { describe, expect, it } from 'vitest';
import { FIGURES, figureOf, power, turnTo } from './figure';

const files = Object.keys(import.meta.glob('/public/scene/figures/*.webp', { query: '?url' }));

describe('figure', () => {
  it('has a drawing and three ink panels for each of its own', () => {
    for (const name of Object.keys(FIGURES)) for (const part of ['', '-eyes', '-bust', '-blade']) expect(files).toContain(`/public/scene/figures/${name}${part}.webp`);
  });
  it('shows a figure of its own for every sin, and lends the Warden to a mode you made', () => {
    for (const m of ['wrath', 'envy', 'greed', 'sloth', 'lust', 'gluttony', 'pride']) expect(figureOf(m)).toEqual({ name: m, borrowed: false });
    expect(new Set(Object.values(FIGURES).map((f) => f.who)).size).toBe(7);
    for (const m of ['own', '', 'toString']) expect(figureOf(m).name in FIGURES).toBe(true);
    expect(figureOf('own')).toEqual({ name: 'wrath', borrowed: true });
  });
  it('turns the light the short way round', () => {
    for (const c of ['#ff2a1f', '#2fe39a', '#ff8a1f', '#4aa8ff', '#ff4fa3', '#a45cff', '#ffd25e']) expect(Math.abs(turnTo(c))).toBeLessThanOrEqual(180);
  });
  it('burns more while it works than while it rests', () => {
    expect(power('think', 0, false)).toBeGreaterThan(power('idle', 0, false));
    expect(power('idle', 0, true)).toBeGreaterThan(power('idle', 0, false));
    expect(power('sleep', 0, false)).toBeLessThan(0.1);
    expect(power('speak', 9, true)).toBe(1);
  });
});
