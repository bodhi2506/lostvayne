/**
 * The little companion that sits on the sword and acts out what Lostvayne is doing. Original, drawn from curves.
 * step() moves it, draw() paints it: 100 units are its height, the origin is between its feet.
 */
export type Mood = 'idle' | 'sleep' | 'listen' | 'think' | 'work' | 'speak' | 'done' | 'error' | 'ask';
export type Beast = 'dragon' | 'serpent' | 'fox' | 'grizzly' | 'goat' | 'boar' | 'lion';

export type Pet = {
  x: number; y: number; vx: number; vy: number; // y: 0 on the sword, negative above it
  dir: 1 | -1; goal: number | null;
  squash: number; vs: number; // a spring: 0 at rest, positive is flat
  mood: Mood; since: number; t: number;
  held: boolean; dizzy: number; blink: number; next: number; still: number;
};
export type World = { width: number; mood: Mood; level: number; look: number; calm: boolean };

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

export function draw(c: CanvasRenderingContext2D, p: Pet, beast: Beast, accent: string, w: World): void {
  const t = p.t, m = p.mood, air = p.y < 0 || p.held;
  const skin = mix('#241a1f', accent, 0.34), dark = mix('#120c0f', accent, 0.16), rim = mix(accent, '#ffffff', 0.12), belly = mix('#3a2a2c', accent, 0.55), bone = '#f4ebe2';
  const breath = Math.sin(t * (m === 'sleep' ? 1.5 : 2.6)) * (m === 'sleep' ? 0.035 : 0.018);
  const walk = p.goal !== null && !air ? t * 11 : 0;
  const fallen = m === 'error' && !air;
  const nod = m === 'speak' ? Math.sin(t * 9) * (1 + 5 * w.level) : m === 'work' ? Math.abs(Math.sin(t * 6)) * 5 : 0;
  const lean = m === 'listen' ? 0.1 + 0.05 * Math.sin(t * 2) : p.held ? Math.sin(t * 7) * 0.18 : walk ? Math.sin(walk) * 0.05 : 0;

  c.save();
  c.lineJoin = c.lineCap = 'round';
  c.scale(p.dir * (1 + p.squash * 0.5 - breath), 1 - p.squash * 0.62 + breath);
  c.rotate(lean);
  if (fallen) { c.translate(0, -48); c.rotate(-Math.PI * 0.94 + Math.sin(t * 5) * 0.03); c.translate(0, 24); }
  const stroke = (width = 2.4, colour: string = rim) => { c.lineWidth = width; c.strokeStyle = colour; c.stroke(); };
  const fill = (colour: string) => { c.fillStyle = colour; c.fill(); };
  const oval = (x: number, y: number, rx: number, ry: number, turn = 0) => { c.beginPath(); c.ellipse(x, y, rx, ry, turn, 0, Math.PI * 2); };
  const line = (pts: number[], close = false) => { c.beginPath(); c.moveTo(pts[0], pts[1]); for (let i = 2; i < pts.length; i += 4) c.quadraticCurveTo(pts[i], pts[i + 1], pts[i + 2], pts[i + 3]); if (close) c.closePath(); };

  // Tail, behind everything
  const wag = Math.sin(t * (m === 'done' ? 14 : m === 'listen' ? 6 : 2.2)) * (m === 'sleep' ? 1 : 5);
  if (beast === 'fox') { line([-14, -12, -44, -8 + wag, -42, -40 + wag, -30, -30, -12, -20], true); fill(skin); stroke(); line([-39, -27 + wag, -45, -34 + wag, -42, -40 + wag, -35, -36 + wag, -34, -28 + wag], true); fill(bone); }
  else if (beast === 'grizzly' || beast === 'goat') { oval(-21, -15 + wag * 0.3, 6, 5); fill(skin); stroke(); }
  else if (beast === 'boar') { line([-19, -14, -30, -12, -28, -20 + wag * 0.5, -25, -26, -32, -24 + wag * 0.5]); stroke(3.4, rim); }
  else {
    line([-14, -8, -38, -2, -40, -20 + wag, -41, -32 + wag, -34, -36 + wag]);
    stroke(beast === 'serpent' ? 11 : 8, rim); stroke(beast === 'serpent' ? 7 : 4, skin);
    if (beast === 'dragon') { line([-38, -34 + wag, -46, -44 + wag, -34, -50 + wag, -24, -44 + wag, -30, -34 + wag], true); fill(accent); }
    if (beast === 'lion') { oval(-34, -38 + wag, 6, 8, 0.4); fill(accent); }
  }
  // Wings of the dragon, the mane of the lion
  if (beast === 'dragon') { const f = air ? Math.sin(t * 30) * 12 : m === 'done' ? Math.sin(t * 16) * 8 : wag * 0.4; line([-12, -32, -34, -56 - f, -46, -48 - f, -36, -44, -36, -36 - f * 0.4, -28, -34, -14, -20], true); fill(dark); stroke(2, accent); }
  if (beast === 'lion') { c.beginPath(); for (let i = 0; i <= 22; i++) { const a = (i / 22) * Math.PI * 2, r = i % 2 ? 26 : 35 + Math.sin(t * 2 + i) * 1.2; c.lineTo(3 + Math.cos(a) * r, -42 + nod * 0.4 + Math.sin(a) * r * 0.92); } c.closePath(); fill(mix('#2a1512', accent, 0.62)); stroke(2); }
  if (beast === 'serpent') {
    const o = (m === 'listen' || m === 'ask' ? 5 : m === 'sleep' ? -6 : 0) + Math.sin(t * 2) * 0.8; // the hood opens when it is awake
    line([-16, -10, -40 - o, -26, -34 - o, -50 + nod, -26 - o * 0.5, -74 + nod, 3, -75 + nod, 32 + o * 0.5, -74 + nod, 40 + o, -50 + nod, 46 + o, -26, 22, -10], true);
    fill(mix('#0d1f18', accent, 0.34)); stroke(2.2);
    for (const s of [-1, 1]) for (let i = 0; i < 3; i++) { line([3 + s * 27, -26 - i * 12 + nod, 3 + s * 32, -30 - i * 12 + nod, 3 + s * (35 + o), -28 - i * 12 + nod]); stroke(2, accent); }
  }
  // Feet
  const foot = (x: number, phase: number) => { oval(x + (walk ? Math.sin(walk + phase) * 5 : 0), -4 - (walk ? Math.max(0, Math.cos(walk + phase)) * 5 : air ? -4 : 0), 8, 5.4); fill(dark); stroke(2); };
  foot(-9, 0); foot(11, Math.PI);
  // Body and head are one soft shape
  c.beginPath();
  c.moveTo(-21, -8);
  c.bezierCurveTo(-27, -30, -26, -64 + nod, 3, -66 + nod);
  c.bezierCurveTo(32, -66 + nod, 31, -32, 23, -8);
  c.bezierCurveTo(18, 0, -16, 0, -21, -8);
  c.closePath();
  const g = c.createLinearGradient(0, -68, 0, 0); g.addColorStop(0, skin); g.addColorStop(1, dark);
  c.fillStyle = g; c.fill(); stroke();
  oval(8, -14, 13, 10); fill(belly);

  // What sits on the head
  const top = -62 + nod, up = m === 'listen' ? -5 : m === 'sleep' ? 4 : 0;
  if (beast === 'dragon') for (const s of [-1, 1]) { line([3 + s * 9 - 4, top + 3, 3 + s * 12 - 9, top - 12 + up, 3 + s * 10 - 18, top - 17 + up, 3 + s * 12 - 2, top - 14 + up, 3 + s * 9 + 5, top + 3], true); fill(bone); stroke(1.8); }
  if (beast === 'goat') for (const s of [-1, 1]) { line([3 + s * 9, top + 4, 3 + s * 12, top - 18 + up, 3 + s * 26, top - 12 + up, 3 + s * 33, top - 6 + up, 3 + s * 28, top + 2 + up]); stroke(7, rim); stroke(4, bone); }
  if (beast === 'fox') for (const s of [-1, 1]) { line([3 + s * 20, top + 14, 3 + s * 24, top - 8 + up, 3 + s * 21, top - 21 + up, 3 + s * 10, top - 12 + up, 3 + s * 4, top + 2], true); fill(skin); stroke(); line([3 + s * 17, top + 7, 3 + s * 20, top - 6 + up, 3 + s * 19, top - 13 + up, 3 + s * 13, top - 6, 3 + s * 9, top + 3], true); fill(belly); }
  if (beast === 'grizzly' || beast === 'lion') for (const s of [-1, 1]) { oval(3 + s * 18, top + 5 + up * 0.5, 7.5, 7.5); fill(skin); stroke(); oval(3 + s * 18, top + 6 + up * 0.5, 3.6, 3.6); fill(belly); }
  if (beast === 'boar') for (const s of [-1, 1]) { line([3 + s * 20, top + 12, 3 + s * 29, top + 2 + up, 3 + s * 27, top - 5 + up, 3 + s * 16, top - 4, 3 + s * 11, top + 3], true); fill(skin); stroke(); }

  // Face, a little towards where it looks
  const eye = -43 + nod, wide = m === 'listen' || m === 'ask' || p.held ? 1.18 : 1, shut = (m === 'sleep' || p.blink < 0) && m !== 'error' && !p.dizzy;
  for (const x of [-3, 17]) {
    if (m === 'error' || p.dizzy) { c.beginPath(); for (const s of [-1, 1]) { c.moveTo(x - 4.5, eye - 4.5 * s); c.lineTo(x + 4.5, eye + 4.5 * s); } stroke(2.8, bone); }
    else if (m === 'done') { c.beginPath(); c.arc(x, eye + 2, 5.4, Math.PI * 1.1, Math.PI * 1.9); stroke(3, bone); }
    else if (shut) { c.beginPath(); c.arc(x, eye - 1, 5, Math.PI * 0.15, Math.PI * 0.85); stroke(2.6, bone); }
    else {
      oval(x, eye, 6.4 * wide, 7.6 * wide); fill(bone);
      const up2 = m === 'think' ? -3.2 : m === 'work' ? 3 : 0;
      oval(x + 1.9, eye + up2, 3.3, 4.2); fill('#160d10'); oval(x + 3, eye + up2 - 1.7, 1.2, 1.4); fill('#ffffff');
    }
  }
  const snout = eye + 13, open = m === 'speak' ? 1.5 + w.level * 8 + Math.abs(Math.sin(t * 13)) * 2 : m === 'done' || p.held ? 5 : 0;
  if (beast === 'boar') { oval(8, snout - 1, 8, 5.6); fill(belly); stroke(1.8); for (const x of [5, 11]) { oval(x, snout - 1, 1.2, 1.9); fill('#160d10'); } for (const s of [-1, 1]) { line([8 + s * 10, snout + 5, 8 + s * 14, snout + 1, 8 + s * 12, snout - 6]); stroke(3.6, bone); } }
  else if (beast === 'grizzly' || beast === 'fox' || beast === 'lion') { oval(8, snout + 1, 9, 6.6); fill(beast === 'fox' ? bone : belly); oval(9, snout - 3, 3.4, 2.4); fill('#160d10'); }
  if (beast === 'goat') { line([4, snout + 9, 6, snout + 20, 10 + wag * 0.4, snout + 21, 13, snout + 16, 13, snout + 9], true); fill(bone); }
  if (open) { oval(8, snout + 5, 4.4, open); fill('#160d10'); if (open > 4) { oval(8, snout + 5 + open * 0.45, 2.8, open * 0.42); fill('#ff7a6a'); } }
  else if (m !== 'error') { c.beginPath(); if (m === 'ask') c.arc(9, snout + 6, 2.2, 0, Math.PI * 2); else c.arc(8, snout + 1.5, 4.4, Math.PI * 0.2, Math.PI * 0.8); stroke(2, bone); }
  if (beast === 'serpent' && Math.sin(t * 1.7) > 0.86) { c.beginPath(); c.moveTo(9, snout + 5); c.lineTo(10, snout + 13); c.lineTo(7, snout + 16); c.moveTo(10, snout + 13); c.lineTo(13, snout + 16); stroke(1.8, '#ff5a6a'); }

  // The hammer: it forges while a tool is at work
  if (m === 'work') {
    const swing = Math.abs(Math.sin(t * 6));
    c.save(); c.translate(33, -17); c.rotate(-0.85 * swing + 0.95); c.beginPath(); c.moveTo(0, 4); c.lineTo(0, -22); stroke(4, '#8a6a55'); c.fillStyle = bone; c.fillRect(-8, -32, 16, 11); c.restore();
    if (swing < 0.3) for (let i = 0; i < 5; i++) { const a = -0.3 - i * 0.55, r = 8 + (0.3 - swing) * 60; oval(55 + Math.cos(a) * r, -3 + Math.sin(a) * r, 1.8, 1.8); fill(i % 2 ? '#ffd9a0' : accent); }
  } else { oval(22, -18, 5, 6.5, -0.5); fill(skin); stroke(2); }
  c.restore();

  // Signs above it are never mirrored
  c.save();
  c.fillStyle = rim; c.textAlign = 'center';
  if (m === 'think') for (let i = 0; i < 3; i++) { c.globalAlpha = 0.35 + 0.65 * Math.max(0, Math.sin(t * 5 - i * 0.9)); c.beginPath(); c.arc(p.dir * 3 - 11 + i * 11, -92, 3.4, 0, Math.PI * 2); c.fill(); }
  if (m === 'ask') { c.font = '700 26px Bahnschrift, sans-serif'; c.fillText('?', p.dir * 4, -84 + Math.sin(t * 4) * 2.5); }
  if (m === 'sleep') for (let i = 0; i < 2; i++) { const k = (t * 0.35 + i * 0.5) % 1; c.globalAlpha = Math.sin(k * Math.PI) * 0.8; c.font = `600 ${11 + k * 8}px Bahnschrift, sans-serif`; c.fillText('z', p.dir * (22 + k * 12), -62 - k * 30); }
  if (m === 'listen') for (let i = 0; i < 2; i++) { c.globalAlpha = 0.25 + 0.75 * Math.min(1, w.level * 2.4); c.beginPath(); c.arc(p.dir * 30, -44, 10 + i * 7, p.dir > 0 ? -0.6 : Math.PI - 0.6, p.dir > 0 ? 0.6 : Math.PI + 0.6); c.lineWidth = 2.6; c.strokeStyle = rim; c.stroke(); }
  if (m === 'done' && p.since < 1.1) for (let i = 0; i < 8; i++) { const a = (i / 8) * Math.PI * 2, r = 30 + p.since * 46; c.globalAlpha = 1 - p.since / 1.1; c.beginPath(); c.arc(Math.cos(a) * r, -40 + Math.sin(a) * r, 2.6, 0, Math.PI * 2); c.fill(); }
  c.restore();
}
