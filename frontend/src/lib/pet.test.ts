import { expect, test } from 'vitest';
import { fps, hop, newPet, step, type World } from './pet';

const world = (more: Partial<World> = {}): World => ({ width: 800, mood: 'idle', level: 0, look: 400, calm: false, ...more });
const run = (p: ReturnType<typeof newPet>, w: World, seconds: number) => { for (let i = 0; i < seconds * 50; i++) step(p, w, 0.02, () => 0.5); };

test('it lands again after a hop, a throw and a fall', () => {
  const p = newPet(400);
  hop(p);
  run(p, world(), 0.1);
  expect(p.y).toBeLessThan(-10);
  run(p, world(), 3);
  expect([p.y, p.vy]).toEqual([0, 0]);
  Object.assign(p, { y: -500, vx: 2500, vy: -300 });
  run(p, world(), 4);
  expect(p.y).toBe(0);
  expect(p.x).toBeGreaterThan(40);
  expect(p.x).toBeLessThan(760);
  expect(Math.abs(p.squash)).toBeLessThan(0.01);
});

test('it falls asleep when nothing happens and wakes for you', () => {
  const p = newPet(400), quiet = world({ calm: true });
  run(p, quiet, 80);
  expect(p.mood).toBe('sleep');
  expect(fps(p, false)).toBeLessThan(10);
  step(p, world({ mood: 'listen' }), 0.02);
  expect([p.mood, p.vy < 0]).toEqual(['listen', true]);
});

test('it paces while thinking, but stays put for people who want less motion', () => {
  const p = newPet(400), calm = newPet(400);
  run(p, world({ mood: 'think' }), 1);
  run(calm, world({ mood: 'think', calm: true }), 1);
  expect(p.x).not.toBe(400);
  expect(calm.x).toBe(400);
  expect(fps(calm, true)).toBe(4);
});

test('nothing moves it while it is held', () => {
  const p = newPet(300);
  Object.assign(p, { held: true, y: -200 });
  run(p, world({ mood: 'think' }), 1);
  expect([p.x, p.y]).toEqual([300, -200]);
});
