/**
 * The seven seals around the dragon while Lostvayne starts: one beast for each sin. They ignite one by one, a crown
 * of black flame grows behind them, and lightning jumps to the next. The last, at the top, is the dragon: wrath.
 * (orb_window.py draws the same around the small widget; both read sins.json.)
 */
import sins from '../../../src/ultron/orb_frames/sins.json';
import { jagged } from './storm';

type Sin = { beast: string; sin: string; shape: number[][]; holes: number[][][] };
const SINS = sins as Sin[];
const TAU = Math.PI * 2;
export const SEALS = SINS.length;

/** Clockwise from the top; the last seal is the top one. */
export const sealAngle = (i: number) => (TAU * (i + 1)) / SEALS - Math.PI / 2;

export class SealRing {
  private litAt: number[] = [];
  private spikes = Array.from({ length: 126 }, (_, i) => ({ tall: 0.35 + 0.65 * Math.abs(Math.sin(i * 127.1) * 43758.5) % 1, phase: i * 2.4 }));
  private bolt: { path: [number, number][]; until: number } | null = null;

  constructor(private ctx: CanvasRenderingContext2D) {}

  get lit() {
    return this.litAt.length;
  }

  /** R: distance of the seals from the middle, in pixels of the canvas; t: seconds. Returns true when one has just ignited. */
  draw(cx: number, cy: number, R: number, progress: number, t: number, fade = 1): boolean {
    const g = this.ctx, done = Math.min(SEALS, progress * SEALS + 1e-6), r = R * 0.135;
    let fresh = false;
    while (this.litAt.length < Math.floor(done)) { this.litAt.push(t); fresh = true; }
    const at = (a: number, d: number): [number, number] => [cx + Math.cos(a) * d * R, cy + Math.sin(a) * d * R];
    g.save();
    g.globalAlpha = fade;
    // the crown
    const n = this.spikes.length, tips: [number, number][] = [];
    g.beginPath();
    for (let j = 0; j <= n * 2; j++) {
      const share = j / (n * 2), a = TAU * share - Math.PI / 2, s = this.spikes[(j >> 1) % n], burns = Math.max(0, Math.min(1, (done / SEALS - share) * 14));
      const tall = s.tall * (0.72 + 0.28 * Math.sin(t * 9 + s.phase)), p = at(a + (j % 2 ? 0.045 * burns : 0), 0.955 + (j % 2 ? 0.035 + (0.04 + 0.19 * burns) * tall : 0));
      if (j) g.lineTo(...p); else g.moveTo(...p);
      if (j % 2 && burns > 0.3) tips.push(p);
    }
    for (let j = n; j >= 0; j--) g.lineTo(...at((TAU * j) / n - Math.PI / 2, 0.925));
    g.closePath();
    const flame = g.createRadialGradient(cx, cy, R * 0.93, cx, cy, R * 1.2);
    flame.addColorStop(0, '#07050c'); flame.addColorStop(0.45, '#12071d'); flame.addColorStop(1, '#6d25b8');
    g.fillStyle = flame; g.fill();
    g.strokeStyle = 'rgba(190,96,255,.55)'; g.lineWidth = 1; g.stroke();
    g.globalCompositeOperation = 'lighter';
    g.strokeStyle = 'rgba(214,120,255,.5)'; g.lineWidth = 1.4; g.beginPath();
    for (const [x, y] of tips) { g.moveTo(cx + (x - cx) * 0.94, cy + (y - cy) * 0.94); g.lineTo(x, y); }
    g.stroke();
    g.globalCompositeOperation = 'source-over';
    g.strokeStyle = '#ff3e22'; g.lineWidth = 2; g.beginPath(); g.arc(cx, cy, R * 0.925, -Math.PI / 2, -Math.PI / 2 + (TAU * done) / SEALS); g.stroke();
    // the way to the next seal
    if (done < SEALS) {
      if (!this.bolt || t > this.bolt.until) {
        const last = Math.floor(done) - 1, reach = last + 0.35 + 0.65 * (done % 1), a0 = sealAngle(last), a1 = sealAngle(reach), path: [number, number][] = [];
        for (let i = 0; i < 5; i++) path.push(...jagged(at(a0 + ((a1 - a0) * i) / 5, 1 + (i ? 0.05 * (Math.random() - 0.5) : 0)), at(a0 + ((a1 - a0) * (i + 1)) / 5, 1 + 0.05 * (Math.random() - 0.5)), R * 0.05).slice(i ? 1 : 0));
        this.bolt = { path, until: t + 0.09 + 0.12 * Math.random() };
      }
      g.lineJoin = 'round'; g.globalCompositeOperation = 'lighter';
      for (const [w, c] of [[9, 'rgba(150,70,255,.22)'], [4, 'rgba(200,130,255,.55)'], [1.6, '#fff4ff']] as const) {
        g.lineWidth = w; g.strokeStyle = c; g.beginPath();
        this.bolt.path.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y)));
        g.stroke();
      }
      g.globalCompositeOperation = 'source-over';
    }
    SINS.forEach((s, i) => {
      const [x, y] = at(sealAngle(i), 1), lit = i < this.litAt.length, flare = lit ? Math.max(0, 1 - (t - this.litAt[i]) / 0.7) : 0, q = r * (1 + 0.4 * flare);
      if (flare > 0) {
        const f = g.createRadialGradient(x, y, 0, x, y, q * 3.2);
        f.addColorStop(0, `rgba(255,240,205,${0.9 * flare})`); f.addColorStop(0.35, `rgba(200,96,255,${0.6 * flare})`); f.addColorStop(1, 'rgba(120,40,220,0)');
        g.globalCompositeOperation = 'lighter'; g.fillStyle = f; g.fillRect(x - q * 3.2, y - q * 3.2, q * 6.4, q * 6.4); g.globalCompositeOperation = 'source-over';
      }
      const dark = lit ? '#2c0614' : '#0a0612';
      g.fillStyle = dark; g.strokeStyle = lit ? '#ff4a28' : '#5b4878'; g.lineWidth = 2; g.beginPath(); g.arc(x, y, q, 0, TAU); g.fill(); g.stroke();
      const k = q * 0.0148, line = (p: number[][]) => p.forEach(([u, v], j) => (j ? g.lineTo(x + u * k, y + v * k) : g.moveTo(x + u * k, y + v * k)));
      g.beginPath(); line(s.shape); g.closePath(); for (const h of s.holes) { line(h); g.closePath(); }
      g.fillStyle = lit ? '#ffe9c8' : '#5b4878'; g.fill('evenodd');
      if (lit) {
        const [lx, ly] = at(sealAngle(i), 1 + 0.135 + 0.1), side = Math.cos(sealAngle(i));
        g.font = `600 ${Math.max(11, Math.round(R * 0.062))}px Bahnschrift, "Segoe UI", sans-serif`; g.textAlign = Math.abs(side) < 0.2 ? 'center' : side > 0 ? 'left' : 'right'; g.textBaseline = 'middle';
        g.globalAlpha = fade * Math.min(1, (t - this.litAt[i]) / 0.5); g.fillStyle = '#f8e9e2'; g.fillText(s.sin, lx, ly); g.globalAlpha = fade;
      }
    });
    g.restore();
    return fresh;
  }
}
