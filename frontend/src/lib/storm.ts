/**
 * Lightning over the whole page, behind everything else. It costs nothing between strikes: a strike is drawn for
 * less than half a second and then the canvas is empty again. No strike when the system asks for less motion.
 */
type Point = [number, number];
type Bolt = { path: Point[]; width: number };

const LIFE = 460; // ms

/** A jagged way from a to b: every stretch is broken in the middle, again and again. */
export function jagged(a: Point, b: Point, rough: number, rand: () => number = Math.random): Point[] {
  let path: Point[] = [a, b];
  for (let shift = rough; shift > 2.5; shift *= 0.54) {
    const next: Point[] = [path[0]];
    for (let i = 1; i < path.length; i++) {
      const [x0, y0] = path[i - 1], [x1, y1] = path[i], len = Math.hypot(x1 - x0, y1 - y0) || 1, off = (rand() - 0.5) * 2 * shift;
      next.push([(x0 + x1) / 2 - ((y1 - y0) / len) * off, (y0 + y1) / 2 + ((x1 - x0) / len) * off], path[i]);
    }
    path = next;
  }
  return path;
}

/** The main bolt and its branches. */
export function strikeFrom(a: Point, b: Point, rand: () => number = Math.random): Bolt[] {
  const reach = Math.hypot(b[0] - a[0], b[1] - a[1]), main = jagged(a, b, reach * 0.13, rand), all: Bolt[] = [{ path: main, width: 2.4 }];
  for (let i = 0; i < 4; i++) {
    const at = Math.floor(main.length * (0.15 + 0.6 * rand())), [x, y] = main[at];
    const way = Math.atan2(b[1] - a[1], b[0] - a[0]) + (rand() < 0.5 ? -1 : 1) * (0.35 + 0.5 * rand()), len = reach * (0.14 + 0.2 * rand());
    all.push({ path: jagged([x, y], [x + Math.cos(way) * len, y + Math.sin(way) * len], len * 0.16, rand), width: 1.2 });
  }
  return all;
}

export class Storm {
  private bolts: Bolt[] = [];
  private began = 0;
  private power = 0;
  private frame = 0;
  private timer = 0;

  /** pace: seconds between strikes that come by themselves; 0 = only when asked. */
  constructor(private canvas: HTMLCanvasElement, private target: () => Point, public pace = 11, public colour = '176, 120, 255', public deep = '140, 50, 230') {
    this.wait();
  }

  private get calm() {
    return window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;
  }

  private wait() {
    this.timer = window.setTimeout(() => {
      if (this.pace > 0 && !document.hidden) this.strike(0.55);
      this.wait();
    }, Math.max(2, this.pace || 5) * 1000 * (0.6 + 0.8 * Math.random()));
  }

  /**
   * A hit, in three beats: black for an instant, a white-violet burst with streaks from one point, and a slow fade.
   * One flash only, however often it is called within a second.
   */
  burst(power = 1) {
    const now = performance.now();
    if (this.calm || now - this.lastBurst < 1000) return;
    this.lastBurst = now;
    this.size();
    this.bolts = [];
    this.power = power;
    this.began = now;
    const [x, y] = this.target();
    this.rays = Array.from({ length: 74 }, () => ({ a: Math.random() * Math.PI * 2, from: 0.05 + 0.3 * Math.random(), len: 0.25 + 0.75 * Math.random(), w: 1 + 7 * Math.random() ** 3 }));
    this.centre = [x, y];
    cancelAnimationFrame(this.frame);
    this.drawBurst();
  }

  private lastBurst = 0;
  private rays: { a: number; from: number; len: number; w: number }[] = [];
  private centre: Point = [0, 0];

  private drawBurst = () => {
    const c = this.canvas.getContext('2d');
    if (!c) return;
    const age = performance.now() - this.began, w = this.canvas.clientWidth, h = this.canvas.clientHeight, dpr = this.canvas.width / (w || 1), [x, y] = this.centre;
    c.setTransform(dpr, 0, 0, dpr, 0, 0);
    c.clearRect(0, 0, w, h);
    if (age > 900) return;
    if (age < 90) {
      c.fillStyle = `rgba(7, 5, 12, ${0.9 * this.power})`;
      c.fillRect(0, 0, w, h);
    } else {
      const t = (age - 90) / 810, fade = (1 - t) ** 2 * this.power, far = Math.hypot(w, h), out = 1 - (1 - t) ** 4;
      const g = c.createRadialGradient(x, y, 0, x, y, far * (0.12 + 0.42 * out));
      g.addColorStop(0, `rgba(255, 250, 255, ${0.95 * fade})`);
      g.addColorStop(0.3, `rgba(${this.colour}, ${0.8 * fade})`);
      g.addColorStop(0.7, `rgba(${this.deep}, ${0.34 * fade})`);
      g.addColorStop(1, `rgba(${this.deep}, 0)`);
      c.fillStyle = g;
      c.fillRect(0, 0, w, h);
      c.globalCompositeOperation = 'lighter';
      for (const r of this.rays) { // long thin wedges, as in a comic
        const a = r.from * far * out * 0.7, b = a + r.len * far * 0.6 * out, cos = Math.cos(r.a), sin = Math.sin(r.a), q = r.w * (1 - t);
        c.fillStyle = `rgba(244, 214, 255, ${0.7 * fade})`;
        c.beginPath();
        c.moveTo(x + cos * a, y + sin * a);
        c.lineTo(x + cos * b - sin * q, y + sin * b + cos * q);
        c.lineTo(x + cos * b + sin * q, y + sin * b - cos * q);
        c.fill();
      }
      c.globalCompositeOperation = 'source-over';
    }
    this.frame = requestAnimationFrame(this.drawBurst);
  };

  private size(): [number, number] {
    const { canvas } = this, w = canvas.clientWidth, h = canvas.clientHeight, dpr = Math.min(2, window.devicePixelRatio || 1);
    if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
    }
    return [w, h];
  }

  strike(power = 1) {
    if (this.calm || performance.now() - this.lastBurst < 900) return;
    const [w, h] = this.size();
    if (!w || !h) return;
    const [tx, ty] = this.target(), side = Math.random();
    const from: Point = side < 0.6 ? [w * (0.08 + 0.84 * Math.random()), -10] : [side < 0.8 ? -10 : w + 10, h * 0.55 * Math.random()];
    this.bolts = strikeFrom(from, [tx, ty]);
    this.power = power;
    this.began = performance.now();
    cancelAnimationFrame(this.frame);
    this.draw();
  }

  private draw = () => {
    const c = this.canvas.getContext('2d');
    if (!c) return;
    const age = performance.now() - this.began, dpr = this.canvas.width / (this.canvas.clientWidth || 1);
    c.setTransform(dpr, 0, 0, dpr, 0, 0);
    c.clearRect(0, 0, this.canvas.width, this.canvas.height);
    if (age > LIFE) return;
    const grown = Math.min(1, age / 70 + 0.2), light = Math.exp(-age / 130) * (0.85 + 0.15 * Math.cos(age / 14)) * this.power;
    c.globalCompositeOperation = 'lighter';
    c.lineJoin = 'round';
    const [x, y] = this.bolts[0].path[0], sky = c.createRadialGradient(x, y, 0, x, y, this.canvas.clientWidth * 0.55);
    sky.addColorStop(0, `rgba(${this.colour}, ${0.16 * light})`);
    sky.addColorStop(1, `rgba(${this.colour}, 0)`);
    c.fillStyle = sky;
    c.fillRect(0, 0, this.canvas.clientWidth, this.canvas.clientHeight);
    for (const { path, width } of this.bolts) {
      c.beginPath();
      path.slice(0, Math.max(2, Math.ceil(path.length * grown))).forEach(([px, py], i) => (i ? c.lineTo(px, py) : c.moveTo(px, py)));
      for (const [wide, tone, a] of [[11, this.colour, 0.07], [5, this.colour, 0.16], [1, '255, 244, 255', 0.95]] as const) {
        c.lineWidth = width * wide;
        c.strokeStyle = `rgba(${tone}, ${Math.min(1, a * light * 1.25)})`;
        c.stroke();
      }
    }
    this.frame = requestAnimationFrame(this.draw);
  };

  stop() {
    window.clearTimeout(this.timer);
    cancelAnimationFrame(this.frame);
  }
}
