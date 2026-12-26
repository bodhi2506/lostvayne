/**
 * The small spirit above the sword that acts out what Lostvayne is doing: the beast of the sin that is on, a mask of black
 * lacquer in black flame, with its weapon. Original, carved from the shapes of our seals (sins.json).
 * step() moves it, draw() paints it: about 100 units high, the origin is on the sword below it.
 */
import sins from '../../../src/ultron/orb_frames/sins.json';

export type Mood = 'idle' | 'sleep' | 'listen' | 'think' | 'work' | 'speak' | 'done' | 'error' | 'ask';
export type Beast = 'dragon' | 'serpent' | 'fox' | 'grizzly' | 'goat' | 'boar' | 'lion';

export type Pet = {
  x: number; y: number; vx: number; vy: number; // y: 0 on the sword, negative above it
  dir: 1 | -1; goal: number | null;
  squash: number; vs: number; // a spring: 0 at rest, positive is flat
  mood: Mood; since: number; t: number;
  held: boolean; dizzy: number; blink: number; next: number; still: number;
};
export type World = { width: number; mood: Mood; level: number; look: number; calm: boolean; away?: [number, number] }; // away: words are written there

export const newPet = (x: number): Pet => ({ x, y: 0, vx: 0, vy: 0, dir: -1, goal: null, squash: 0, vs: 0, mood: 'idle', since: 0, t: 0, held: false, dizzy: 0, blink: 2, next: 5, still: 0 });

const EDGE = 44, GRAVITY = 2100, SLEEPY = 75;

/** One step of *dt* seconds. *chance* is Math.random, except in a test. */
export function step(p: Pet, w: World, dt: number, chance: () => number = Math.random): void {
  dt = Math.min(dt, 0.05);
  p.t += dt;
  const wanted: Mood = w.mood === 'idle' && p.still > SLEEPY ? 'sleep' : w.mood;
  if (wanted !== p.mood) {
    if (wanted === 'done' && !w.calm) hop(p, 420);
    if (wanted === 'listen' && p.mood === 'sleep') hop(p, 260);
    p.mood = wanted;
    p.since = 0;
    p.goal = null;
  }
  p.since += dt;
  p.still = w.mood === 'idle' && !p.held && p.y === 0 && p.goal === null ? p.still + dt : 0;
  p.blink -= dt;
  if (p.blink < -0.13) p.blink = 1.6 + chance() * 3.5;
  p.dizzy = Math.max(0, p.dizzy - dt);

  const pull = -170 * p.squash - 13 * p.vs; // the spring that makes it soft
  p.vs += pull * dt;
  p.squash = Math.max(-0.35, Math.min(0.5, p.squash + p.vs * dt));

  if (p.held) return;
  if (p.y < 0 || p.vy < 0) {
    p.vy += GRAVITY * dt;
    p.x += p.vx * dt;
    p.y += p.vy * dt;
    if (p.y >= 0) {
      p.y = 0;
      p.vs = Math.min(9, p.vy / 110); // the harder it lands, the flatter it gets
      if (p.vy > 900) p.dizzy = 1.6;
      p.vy = p.vy > 520 ? -p.vy * 0.28 : 0;
      p.vx *= 0.4;
    }
  } else {
    p.vx = 0;
    if (p.mood === 'think' && !w.calm) {
      // Up and down on the blade, as one does
      p.goal ??= p.x + (p.dir > 0 ? -90 : 90);
    } else if (p.mood === 'idle' && !w.calm && (p.next -= dt) < 0) {
      p.next = 7 + chance() * 11;
      p.goal = p.x + (chance() - 0.5) * 260;
    }
    if (w.away && !w.calm) {
      const [a, b] = w.away, to = p.goal ?? p.x;
      if (to > a && to < b) p.goal = p.x <= a ? (p.goal === null ? null : a) : p.x >= b ? (p.goal === null ? null : b) : p.x - a < b - p.x && a > EDGE ? a : b;
    }
    if (p.goal !== null) {
      p.goal = Math.max(EDGE, Math.min(w.width - EDGE, p.goal));
      const left = p.goal - p.x, pace = p.mood === 'think' ? 52 : 38;
      if (Math.abs(left) < 2) p.goal = null;
      else {
        p.dir = left > 0 ? 1 : -1;
        p.x += p.dir * Math.min(Math.abs(left), pace * dt);
      }
    } else if (p.mood !== 'sleep' && Math.abs(w.look - p.x) > 30) p.dir = w.look > p.x ? 1 : -1;
  }
  if (p.x < EDGE) { p.x = EDGE; p.vx = Math.abs(p.vx) * 0.6; }
  if (p.x > w.width - EDGE) { p.x = w.width - EDGE; p.vx = -Math.abs(p.vx) * 0.6; }
}

export function hop(p: Pet, power = 380): void {
  if (p.held) return;
  p.vy = -power;
  p.y = Math.min(p.y, -0.01);
  p.vs = -3.4;
  p.still = 0;
}

/** Whether another picture is needed soon: a sleeping one costs next to nothing. */
export const fps = (p: Pet, calm: boolean): number => (calm ? 4 : p.y < 0 || p.held || Math.abs(p.vs) > 0.05 || p.goal !== null ? 30 : p.mood === 'sleep' ? 8 : 20);

const mix = (a: string, b: string, k: number): string => {
  const [x, y] = [a, b].map((h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)));
  return `rgb(${x.map((v, i) => Math.round(v + (y[i] - v) * k)).join(',')})`;
};

type Face = { shape: number[][]; eyes: number[][][]; marks: number[][][] };
/** Which holes of a seal are its eyes; the others are nose and scars. */
const EYES: Partial<Record<Beast, [number, number]>> = { serpent: [2, 3], lion: [2, 3] };
const FACES = Object.fromEntries((sins as { beast: string; shape: number[][]; holes: number[][][] }[]).map((f) => {
  const e = EYES[f.beast as Beast] ?? [0, 1];
  return [f.beast, { shape: f.shape, eyes: e.map((n) => f.holes[n]), marks: f.holes.filter((_, n) => !e.includes(n)) }];
})) as Record<Beast, Face>;
const MASK = 0.56, BONE = '#f6ece0', HOT = '#fff4dc';

/** The weapon of each sin, our own drawing of each: a short sword, a war hammer, a four-part staff, a spear, a bow of light, an orb, an axe. */
function weapon(c: CanvasRenderingContext2D, beast: Beast, accent: string, t: number, lit: number): void {
  const path = (pts: number[], fill?: string, line?: string, width = 2, close = true) => {
    c.beginPath();
    for (let i = 0; i < pts.length; i += 2) c.lineTo(pts[i], pts[i + 1]);
    if (close) c.closePath();
    if (fill) { c.fillStyle = fill; c.fill(); }
    if (line) { c.strokeStyle = line; c.lineWidth = width; c.stroke(); }
  };
  const steel = mix('#8f8794', accent, 0.18), dark = '#1a1118', edge = lit > 0.5 ? HOT : BONE;
  if (beast === 'dragon') {
    path([-5, 14, -6, -34, -2, -58, 6, -46, 5, 14], steel, dark, 1.5);
    path([1, 12, 1, -48, 6, -45, 5, 12], edge);
    path([-14, 12, 14, 12, 11, 18, -11, 18], accent, dark, 1.5);
    path([-3.5, 18, 3.5, 18, 3, 44, -3, 44], dark, accent, 1.5);
    for (let y = 23; y < 43; y += 6) path([-3, y, 3, y + 4], undefined, accent, 1.6, false);
  } else if (beast === 'serpent') {
    path([-3, -30, 3, -30, 3, 48, -3, 48], dark, accent, 1.5);
    path([-24, -52, 24, -52, 28, -44, 28, -30, 24, -24, -24, -24, -28, -30, -28, -44], steel, dark, 1.5);
    path([-24, -52, 24, -52, 28, -44, -28, -44], edge);
    path([-8, -48, 8, -48, 8, -28, -8, -28], accent, dark, 1.5);
  } else if (beast === 'fox') {
    const sway = Math.sin(t * 2.2) * 5;
    const joints = [-34, -40 + sway, -16, -52, 4, -26, 22, -46 - sway, 34, -10];
    for (let i = 0; i < 8; i += 2) {
      const [x0, y0, x1, y1] = joints.slice(i, i + 4), dx = x1 - x0, dy = y1 - y0;
      path([x0 + dx * 0.1, y0 + dy * 0.1, x0 + dx * 0.9, y0 + dy * 0.9], undefined, dark, 8.5, false);
      path([x0 + dx * 0.12, y0 + dy * 0.12, x0 + dx * 0.88, y0 + dy * 0.88], undefined, i % 4 ? accent : edge, 5, false);
    }
    path(joints, undefined, steel, 1.6, false);
  } else if (beast === 'grizzly') {
    path([-2.4, -32, 2.4, -32, 2.4, 50, -2.4, 50], mix('#5b4a3a', accent, 0.25), dark, 1.4);
    path([0, -66, 9, -44, 4, -30, -4, -30, -9, -44], steel, dark, 1.5);
    path([0, -64, 8, -44, 3, -31, 0, -31], edge);
    path([3, -28, 20 + Math.sin(t * 3) * 4, -22, 5, -18], accent);
  } else if (beast === 'goat') {
    c.beginPath(); c.arc(14, -6, 50, Math.PI * 0.72, Math.PI * 1.28); c.lineWidth = 6; c.strokeStyle = accent; c.stroke(); c.lineWidth = 2; c.strokeStyle = HOT; c.stroke();
    const [x, y0, y1] = [14 + Math.cos(Math.PI * 0.72) * 50, -6 + Math.sin(Math.PI * 0.72) * 50, -6 + Math.sin(Math.PI * 1.28) * 50], pull = lit * 20;
    path([x, y0, x + pull, -6, x, y1], undefined, HOT, 1.4, false);
    path([x + pull, -6, -58 + pull, -6], undefined, HOT, 2.4, false);
    path([-58 + pull, -12, -70 + pull, -6, -58 + pull, 0], accent);
  } else if (beast === 'boar') {
    const y = -50 + Math.sin(t * 2.4) * 4, g = c.createRadialGradient(28, y - 5, 1, 32, y, 15);
    g.addColorStop(0, '#ffffff'); g.addColorStop(0.35, accent); g.addColorStop(1, '#150a1e');
    c.beginPath(); c.arc(32, y, 14, 0, Math.PI * 2); c.fillStyle = g; c.fill(); c.lineWidth = 1.6; c.strokeStyle = BONE; c.stroke();
    const s = 5 + Math.sin(t * 3) * 1.5; // a star caught in the crystal
    path([32, y - s * 1.7, 32 + s * 0.3, y - s * 0.3, 32 + s * 1.7, y, 32 + s * 0.3, y + s * 0.3, 32, y + s * 1.7, 32 - s * 0.3, y + s * 0.3, 32 - s * 1.7, y, 32 - s * 0.3, y - s * 0.3], HOT);
  } else {
    path([-3, -40, 3, -40, 3, 50, -3, 50], dark, accent, 1.6);
    c.beginPath(); c.arc(0, -46, 30, Math.PI * 0.95, Math.PI * 2.05, true); c.quadraticCurveTo(0, -30, -29, -42); c.closePath();
    c.fillStyle = steel; c.fill(); c.lineWidth = 1.5; c.strokeStyle = dark; c.stroke();
    c.beginPath(); c.arc(0, -46, 30, Math.PI * 0.12, Math.PI * 0.88); c.lineWidth = 3; c.strokeStyle = edge; c.stroke();
    path([-6, -56, 6, -56, 6, -40, -6, -40], accent, dark, 1.4);
  }
}

/** A mask of black lacquer in black flame, with burning eyes: the beast of the sin that is on. */
export function draw(c: CanvasRenderingContext2D, p: Pet, beast: Beast, accent: string, w: World): void {
  const t = p.t, m = p.mood, face = FACES[beast] ?? FACES.dragon, air = p.y < 0 || p.held;
  const low = m === 'sleep', hurt = m === 'error' || p.dizzy > 0, colour = hurt ? '#a63ad6' : accent;
  const float = low ? 4 : air ? 0 : Math.sin(t * 1.9) * 2.6 - 4;
  const heat = low ? 0.18 : m === 'think' ? 1.05 : m === 'speak' ? 0.7 + 0.8 * w.level : m === 'listen' ? 0.55 + 0.9 * w.level : m === 'work' ? 0.95 : m === 'done' ? 1.25 : air ? 1 : 0.6;
  const swing = m === 'work' ? Math.sin(t * 7.5) : 0, spin = m === 'done' && p.since < 0.7 ? (1 - (1 - p.since / 0.7) ** 3) * Math.PI * 2 : 0, struck = air && p.vy < 0 && !p.held ? 1 : 0;

  c.save();
  c.lineJoin = c.lineCap = 'round';
  c.translate(0, -38 + float);
  c.scale(1 + p.squash * 0.4, 1 - p.squash * 0.5);
  c.rotate((p.goal !== null && !air ? 0.13 * p.dir : 0) + (m === 'listen' ? 0.09 * p.dir : 0) + (hurt ? 0.38 + Math.sin(t * 31) * 0.03 : 0) + (p.held ? Math.sin(t * 7) * 0.2 : 0));

  // Black flame: curling tongues that lean upward, burning at their tips
  const tongue = (reach: number, tip: string, base: string, rim: number) => {
    const n = 8, from = Math.PI * 0.96, to = Math.PI * 2.04, at = (a: number, r: number): [number, number] => [Math.cos(a) * r * 1.04, Math.sin(a) * r];
    c.beginPath();
    c.moveTo(...at(from, 25));
    for (let i = 0; i < n; i++) {
      const a0 = from + ((to - from) * i) / n, a1 = from + ((to - from) * (i + 1)) / n, am = (a0 + a1) / 2;
      const lick = 0.5 + 0.32 * Math.sin(t * 5.1 + i * 2.7) + 0.18 * Math.sin(t * 8.9 + i * 1.6), up = 0.45 + 0.75 * Math.abs(Math.sin(am)) ** 1.5;
      const len = reach * (7 + 25 * lick * heat) * up, side = Math.sin(t * 2.6 + i * 1.9) * 5 + Math.cos(am) * -5;
      const [tx, ty] = at(am, 25 + len);
      const [qx, qy] = at(a0 - 0.05, 26 + len * 0.62), [zx, zy] = at(am + 0.1, 25 + len * 0.3);
      c.quadraticCurveTo(qx + side * 0.2, qy, tx + side, ty - len * 0.25);
      c.quadraticCurveTo(zx + side * 0.5, zy, ...at(a1, 25));
    }
    c.quadraticCurveTo(20, 24, 0, 30);
    c.quadraticCurveTo(-20, 24, ...at(from, 25));
    c.closePath();
    const f = c.createLinearGradient(0, -25 - 30 * heat, 0, 6);
    f.addColorStop(0, tip); f.addColorStop(0.75, base); f.addColorStop(1, base);
    c.fillStyle = f; c.fill();
    if (rim) { c.strokeStyle = tip; c.lineWidth = rim; c.stroke(); }
  };
  c.save(); c.globalAlpha = low ? 0.4 : 0.95; tongue(1.15, mix(colour, '#ffffff', 0.22), mix(colour, '#000000', 0.45), 0); c.restore();
  tongue(0.78, m === 'think' ? '#12061d' : mix('#0b060b', colour, 0.18), '#070306', 0);

  // Its weapon, between the flame and the mask: at rest across the back, swung while a tool is at work, a full circle when something is done
  c.save();
  c.translate(beast === 'boar' ? 0 : 5, 2);
  if (beast !== 'boar') c.rotate((beast === 'goat' ? 0.25 : 0.72) + swing * 0.75 + spin - struck * 1.1 + (low ? 0.5 : 0));
  c.scale(0.92, 0.92);
  if (low) c.globalAlpha = 0.6;
  if (spin || Math.abs(swing) > 0.3) { c.beginPath(); c.arc(0, 0, 58, -Math.PI / 2 - (spin ? 1.7 : swing * 0.9), -Math.PI / 2, !spin && swing < 0); c.lineWidth = 7; c.strokeStyle = colour; c.save(); c.globalAlpha = 0.5; c.stroke(); c.restore(); }
  weapon(c, beast, accent, t, m === 'work' || struck || spin ? 1 : 0);
  c.restore();

  // The mask, carved in two planes
  const poly = (pts: number[][], k = 1, squeeze = 1) => {
    const [mx, my] = [0, 1].map((n) => pts.reduce((q, v) => q + v[n], 0) / pts.length);
    c.beginPath();
    for (const [x, y] of pts) c.lineTo((mx + (x - mx) * k) * MASK, (my + (y - my) * k * squeeze) * MASK);
    c.closePath();
  };
  c.save();
  poly(face.shape);
  c.lineWidth = 4.4; c.strokeStyle = '#050205'; c.stroke();
  const g = c.createLinearGradient(-26, -28, 24, 28);
  g.addColorStop(0, mix('#3a2a33', colour, 0.3)); g.addColorStop(0.5, '#190f15'); g.addColorStop(1, '#0b0609');
  c.fillStyle = g; c.fill();
  c.lineWidth = 1.7; c.strokeStyle = mix(colour, '#ffffff', 0.12); c.stroke();
  c.clip();
  c.fillStyle = mix('#241820', colour, 0.42); c.globalAlpha = 0.5;
  c.beginPath(); c.moveTo(-1, -40); c.lineTo(-40 * p.dir, -40); c.lineTo(-40 * p.dir, 6); c.lineTo(-3 * p.dir, 34); c.closePath(); c.fill();
  c.restore();
  c.fillStyle = mix('#0b0609', colour, 0.72);
  for (const h of face.marks) { poly(h); c.fill(); }

  // Eyes: the one thing to look at
  const blink = p.blink < 0 && !hurt ? 0.12 : 1, open = low ? 0.14 : m === 'think' ? 0.62 : m === 'work' ? 0.75 : m === 'listen' || m === 'ask' || p.held ? 1.35 : 1.05;
  c.save();
  c.shadowColor = colour; c.shadowBlur = low ? 3 : 9 + 7 * heat;
  for (const [n, e] of face.eyes.entries()) {
    if (hurt && n === 0) continue; // one has gone out
    poly(e, 1.5, open * blink); c.fillStyle = colour; c.fill();
    c.shadowBlur = 0;
    poly(e, 0.95, open * blink); c.fillStyle = low ? colour : HOT; c.fill();
    c.shadowBlur = 9 + 7 * heat;
  }
  c.restore();
  if (hurt) { c.beginPath(); c.moveTo(-3, -27); c.lineTo(2, -13); c.lineTo(-4, -4); c.lineTo(4, 9); c.lineWidth = 2; c.strokeStyle = colour; c.stroke(); } // cracked
  c.restore();

  // Signs around it
  c.save();
  c.strokeStyle = c.fillStyle = mix(accent, '#ffffff', 0.25);
  c.lineCap = 'round';
  if (m === 'ask') { c.font = '700 24px Bahnschrift, sans-serif'; c.textAlign = 'center'; c.lineWidth = 5; c.strokeStyle = '#0b0609'; c.strokeText('?', -34, -66 + Math.sin(t * 4) * 2); c.fillText('?', -34, -66 + Math.sin(t * 4) * 2); }
  if (m === 'listen') for (let i = 0; i < 2; i++) { c.globalAlpha = 0.2 + 0.8 * Math.min(1, w.level * 2.4); c.beginPath(); const s = p.dir > 0 ? 0 : Math.PI; c.arc(p.dir * 26, -40, 12 + i * 7, s - 0.55, s + 0.55); c.lineWidth = 2.4; c.stroke(); }
  if (m === 'work' && Math.abs(swing) > 0.86) for (let i = 0; i < 5; i++) { const a = -0.2 - i * 0.5, r = 14 + ((t * 60 + i * 7) % 22); c.beginPath(); c.arc(p.dir * 30 + Math.cos(a) * r, -20 + Math.sin(a) * r, 1.6, 0, Math.PI * 2); c.fill(); }
  if (!low && !w.calm) for (let i = 0; i < 4; i++) { const k = (t * (0.35 + i * 0.06) + i * 0.31) % 1; c.globalAlpha = (1 - k) * 0.7 * heat; c.beginPath(); c.arc(Math.sin(i * 5 + t) * 15, -52 - k * 44, 1.7 * (1 - k) + 0.4, 0, Math.PI * 2); c.fill(); }
  c.restore();
}
