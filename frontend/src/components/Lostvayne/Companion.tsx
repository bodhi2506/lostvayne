/** The spirit above the sword: it acts out what Lostvayne does, and it plays Full Counter: strike the ember back before it falls. */
import { useEffect, useRef, useState, type RefObject } from 'react';
import { draw, fps, hop, newPet, step, type Beast, type Mood } from '../../lib/pet';

const BOX = 120, SCALE = 0.6, BALL = 44, BEST = 'lostvayne.ember';
type Live = { mood: Mood; level: number };

export function Companion({ live, beast, accent }: { live: RefObject<() => Live>; beast: Beast; accent: string }) {
  const field = useRef<HTMLDivElement>(null), canvas = useRef<HTMLCanvasElement>(null), ball = useRef<HTMLButtonElement>(null);
  const pet = useRef(newPet(innerWidth * 0.8)), look = useRef({ beast, accent });
  const drag = useRef({ id: -1, x: 0, y: 0, vx: 0, vy: 0, at: 0, moved: false });
  const ember = useRef({ on: false, x: 0, y: 0, vx: 0, vy: 0, hits: 0 });
  const [game, setGame] = useState<{ on: boolean; hits: number; end: string }>({ on: false, hits: 0, end: '' });
  look.current = { beast, accent };

  useEffect(() => {
    const el = canvas.current!, c = el.getContext('2d')!, still = matchMedia('(prefers-reduced-motion: reduce)');
    const k = Math.min(2.5, Math.max(1.5, devicePixelRatio || 1));
    el.width = el.height = BOX * k;
    let raf = 0, last = performance.now(), shown = 0, pointer = innerWidth / 2, looked = 0, away: [number, number] | undefined;
    const words = (): [number, number] | undefined => {
      const f = field.current!.getBoundingClientRect(), r = document.querySelector('.jv-live')?.firstChild;
      if (!r) return undefined;
      const range = document.createRange();
      range.selectNodeContents(r.parentElement!);
      const b = range.getBoundingClientRect();
      return b.width && b.bottom > f.bottom - 84 ? [b.left - f.left - 46, b.right - f.left + 46] : undefined;
    };
    const seen = (e: PointerEvent) => { pointer = e.clientX; };
    const frame = (now: number) => {
      raf = requestAnimationFrame(frame);
      const p = pet.current, dt = Math.min(0.05, (now - last) / 1000), l = live.current(), width = field.current!.clientWidth, e = ember.current;
      if (now - shown < 1000 / (e.on ? 40 : fps(p, still.matches)) - 4) return;
      last = shown = now;
      if (now - looked > 500) { looked = now; away = e.on ? undefined : words(); } // it does not walk over what is written there
      const w = { width, mood: l.mood, level: l.level, look: e.on ? e.x : pointer, calm: still.matches, away };
      if (e.on && !p.held && p.y === 0) p.goal = e.x; // it runs after the ember
      step(p, w, dt);
      if (e.on) {
        e.vy += 620 * dt;
        e.x += e.vx * dt;
        e.y += e.vy * dt;
        if (e.x < BALL / 2 || e.x > width - BALL / 2) { e.vx *= -0.8; e.x = Math.min(width - BALL / 2, Math.max(BALL / 2, e.x)); }
        if (e.y < -innerHeight + 190) { e.y = -innerHeight + 190; e.vy = Math.abs(e.vy) * 0.3; }
        if (e.y > -14) {
          e.on = false;
          const best = Number(localStorage.getItem(BEST)) || 0;
          if (e.hits > best) localStorage.setItem(BEST, String(e.hits));
          setGame({ on: false, hits: e.hits, end: e.hits > best && e.hits > 1 ? `${e.hits} × Full Counter, your best` : `${e.hits} × Full Counter. Best: ${Math.max(best, e.hits)}` });
        }
        ball.current!.style.transform = `translate(${e.x - BALL / 2}px, ${e.y - BALL}px) rotate(${e.x * 1.4}deg)`;
      }
      c.setTransform(k, 0, 0, k, 0, 0);
      c.clearRect(0, 0, BOX, BOX);
      c.translate(BOX / 2, BOX - 8);
      if (p.y < 0 && !p.held) { c.globalAlpha = Math.max(0, 0.3 + p.y / 500); c.beginPath(); c.ellipse(0, 4, 13, 2, 0, 0, 7); c.fillStyle = '#000'; c.fill(); c.globalAlpha = 1; }
      c.scale(SCALE, SCALE);
      draw(c, p, look.current.beast, look.current.accent, w);
      el.style.transform = `translate(${p.x - BOX / 2}px, ${p.y}px)`;
    };
    raf = requestAnimationFrame(frame);
    addEventListener('pointermove', seen, { passive: true });
    return () => { cancelAnimationFrame(raf); removeEventListener('pointermove', seen); };
  }, [live]);

  useEffect(() => {
    if (!game.end) return;
    const id = setTimeout(() => setGame((g) => ({ ...g, end: '' })), 4000);
    return () => clearTimeout(id);
  }, [game.end]);

  const kick = (from: number) => {
    const e = ember.current, w = field.current!.clientWidth;
    if (!e.on) Object.assign(e, { on: true, x: Math.min(w - 60, Math.max(60, pet.current.x)), y: -120, vx: (w / 2 - pet.current.x) * 0.25, hits: 0 });
    e.hits++;
    e.vy = -520 - Math.min(160, e.hits * 8);
    e.vx = Math.max(-320, Math.min(320, e.vx * 0.4 + from * 9));
    setGame({ on: true, hits: e.hits, end: '' });
  };
  const poke = () => { hop(pet.current); pet.current.still = 0; if (!ember.current.on) kick(0); };

  return (
    <div className="lv-pet" ref={field}>
      <canvas
        ref={canvas}
        role="button"
        tabIndex={0}
        aria-label="The spirit of your sin. Press it to play Full Counter: strike the ember back before it falls."
        onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); if (ember.current.on) kick(0); else poke(); } }}
        onPointerDown={(e) => {
          e.currentTarget.setPointerCapture(e.pointerId);
          drag.current = { id: e.pointerId, x: e.clientX, y: e.clientY, vx: 0, vy: 0, at: performance.now(), moved: false };
        }}
        onPointerMove={(e) => {
          const d = drag.current, p = pet.current, now = performance.now();
          if (d.id !== e.pointerId) return;
          if (!d.moved && Math.hypot(e.clientX - d.x, e.clientY - d.y) < 7) return;
          const ms = Math.max(8, now - d.at);
          d.vx = d.vx * 0.5 + ((e.clientX - d.x) / ms) * 500;
          d.vy = d.vy * 0.5 + ((e.clientY - d.y) / ms) * 500;
          if (!d.moved) p.held = d.moved = true;
          else { p.x += e.clientX - d.x; p.y = Math.min(0, p.y + e.clientY - d.y); }
          Object.assign(d, { x: e.clientX, y: e.clientY, at: now });
        }}
        onPointerUp={() => {
          const d = drag.current, p = pet.current;
          if (d.id < 0) return;
          d.id = -1;
          if (!d.moved) return poke();
          const fresh = performance.now() - d.at < 90;
          Object.assign(p, { held: false, goal: null, vx: fresh ? Math.max(-1400, Math.min(1400, d.vx)) : 0, vy: fresh ? Math.max(-1300, Math.min(900, d.vy)) : 0, y: Math.min(p.y, -0.01) });
        }}
        onPointerCancel={() => { drag.current.id = -1; pet.current.held = false; }}
      />
      <button ref={ball} type="button" className={`lv-ember${game.on ? ' on' : ''}`} tabIndex={-1} aria-hidden={!game.on} aria-label="Strike the ember back"
        onPointerDown={(e) => { const b = e.currentTarget.getBoundingClientRect(); kick(b.left + b.width / 2 - e.clientX); }} />
      {(game.on || game.end) && <output className="lv-score">{game.on ? game.hits : game.end}</output>}
    </div>
  );
}
