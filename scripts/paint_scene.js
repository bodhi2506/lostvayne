// The world behind Lostvayne, painted with code: a violet night over a fallen kingdom.
// Original artwork. scripts/paint_scene.py runs this in a hidden Chrome and saves the layers.
const INK = '#07050c', PLUM = '#150a22', VIOLET = '#8a35e8', MAGENTA = '#d24bff', EMBER = '#ff3a24', GOLD = '#f0b23a';

function random(seed) {
  let s = seed;
  return () => ((s = (s * 16807) % 2147483647) - 1) / 2147483646;
}
function sheet(w, h) {
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  return [c, c.getContext('2d')];
}
/** A smooth closed (or open) line through points. A point with a third value is a sharp corner. */
function smooth(points, closed = true, tight = 0.5) {
  const p = new Path2D(), n = points.length, at = (i) => (closed ? points[(i + n) % n] : points[Math.max(0, Math.min(n - 1, i))]);
  p.moveTo(at(0)[0], at(0)[1]);
  for (let i = 0; i < (closed ? n : n - 1); i++) {
    const [a, b, c, d] = [at(i - 1), at(i), at(i + 1), at(i + 2)], k = tight / 3 * 2;
    const c1 = b[2] ? b : [b[0] + (c[0] - a[0]) * k / 2, b[1] + (c[1] - a[1]) * k / 2], c2 = c[2] ? c : [c[0] - (d[0] - b[0]) * k / 2, c[1] - (d[1] - b[1]) * k / 2];
    p.bezierCurveTo(c1[0], c1[1], c2[0], c2[1], c[0], c[1]);
  }
  if (closed) p.closePath();
  return p;
}
/** Value noise, several octaves. */
function noise(seed) {
  const r = random(seed), t = Float32Array.from({ length: 65536 }, r), v = (x, y) => t[((y & 255) << 8) | (x & 255)];
  const one = (x, y) => {
    const i = Math.floor(x), j = Math.floor(y), f = x - i, g = y - j, a = f * f * (3 - 2 * f), b = g * g * (3 - 2 * g);
    return (v(i, j) * (1 - a) + v(i + 1, j) * a) * (1 - b) + (v(i, j + 1) * (1 - a) + v(i + 1, j + 1) * a) * b;
  };
  return (x, y, o = 5) => { let s = 0, a = 0.5; for (let k = 0; k < o; k++) { s += a * one(x, y); x = x * 2.03 + 17; y = y * 2.03 + 9; a *= 0.5; } return s; };
}

function sky(W, H) {
  const [c, g] = sheet(W, H), n = noise(11), im = g.createImageData(W / 2, H / 2), d = im.data;
  const mix = (a, b, k) => a.map((v, i) => v + (b[i] - v) * k), clamp = (x) => Math.max(0, Math.min(1, x));
  for (let y = 0; y < H / 2; y++) for (let x = 0; x < W / 2; x++) {
    const u = x / (W / 2), v = y / (H / 2), dx = (u - 0.5) * 1.78, dy = v - 0.46, r = Math.hypot(dx, dy);
    const warp = n(u * 5 + 3, v * 4), cloud = clamp((n(u * 6 + warp * 2.2, v * 9 + warp * 2.6) - 0.36) * 3.2);
    let col = mix([7, 5, 12], [40, 14, 66], clamp(v * 1.5));                        // night, lighter toward the ground
    col = mix(col, [126, 42, 172], clamp((v - 0.42) * 2.1) * 0.62 * (1 - clamp(Math.abs(dx) - 0.25) * 0.8)); // the horizon burns
    col = mix(col, [92, 26, 128], Math.exp(-r * r * 9) * 0.55);                      // light around the ring
    col = mix(col, [6, 3, 12], cloud * (0.86 - 0.35 * v));                            // black clouds
    const lit = clamp((n(u * 6 + warp * 2.2, v * 9 + warp * 2.6 + 0.16) - 0.36) * 3.2) - cloud;
    col = col.map((q, i) => q + Math.max(0, lit) * [150, 52, 210][i] * (0.35 + 0.9 * v)); // their lower edges glow
    const i = (y * W / 2 + x) * 4, grain = (n(x * 0.9, y * 0.9, 1) - 0.5) * 5;
    d[i] = col[0] + grain; d[i + 1] = col[1] + grain * 0.7; d[i + 2] = col[2] + grain; d[i + 3] = 255;
  }
  const [s, sg] = sheet(W / 2, H / 2);
  sg.putImageData(im, 0, 0);
  g.imageSmoothingQuality = 'high';
  g.drawImage(s, 0, 0, W, H);
  const r = random(5); // stars where the clouds are open
  for (let i = 0; i < 130; i++) { g.fillStyle = `rgba(225,190,255,${0.12 + 0.5 * r() ** 3})`; const q = 0.5 + 1.3 * r() ** 3; g.fillRect(r() * W, r() * H * 0.5, q, q); }
  return c;
}

/** What is left of the kingdom, in the haze. */
function ruins(W, H) {
  const [c, g] = sheet(W, H), r = random(23), base = H * 0.80;
  const range = (seed, y0, high, fill) => {
    const n = noise(seed);
    g.beginPath(); g.moveTo(0, H);
    for (let x = 0; x <= W; x += 5) { const side = Math.abs(x / W - 0.5) * 2; g.lineTo(x, y0 - high * (0.18 + 0.82 * side ** 1.4) * (0.35 + 1.1 * n(x / 150, seed, 5))); }
    g.lineTo(W, H); g.fillStyle = fill; g.fill();
  };
  range(3, base - 6, H * 0.36, '#2a1040');
  const tower = (x, w, h, fill) => {
    const y = base + 16, p = new Path2D(), top = y - h;
    p.moveTo(x, y); p.lineTo(x + w * 0.05, top + 12);
    for (let i = 0; i <= 6; i++) p.lineTo(x + w * (0.05 + 0.9 * i / 6), top + (r() - 0.3) * h * 0.22 + (i > 3 ? h * 0.12 * (i - 3) * (r() * 0.7 + 0.3) : 0));
    p.lineTo(x + w, y); p.closePath();
    g.fillStyle = fill; g.fill(p);
    g.save(); g.clip(p); // stones catch the light only on the side of the ring
    const inward = x < W / 2 ? 1 : -1, gr = g.createLinearGradient(inward > 0 ? x + w : x, 0, inward > 0 ? x + w * 0.55 : x + w * 0.45, 0);
    gr.addColorStop(0, 'rgba(176,74,236,.62)'); gr.addColorStop(1, 'rgba(120,40,190,0)'); g.fillStyle = gr; g.fillRect(x, top - 40, w, h + 60);
    g.fillStyle = 'rgba(8,3,14,.35)'; for (let i = 0; i < h / 13; i++) g.fillRect(x + (r() * w), top + i * 13, 6 + r() * 16, 2);
    g.restore();
    if (r() > 0.4) { const q = x + w * (0.38 + 0.2 * r()), v = top + h * 0.45, u = Math.max(2.4, w * 0.045); g.fillStyle = 'rgba(255,170,120,.85)'; g.beginPath(); g.moveTo(q - u, v + u * 4); g.lineTo(q - u, v); g.quadraticCurveTo(q, v - u * 2.4, q + u, v); g.lineTo(q + u, v + u * 4); g.fill(); }
  };
  for (const [x, w, h] of [[0.04, 54, 190], [0.085, 80, 290], [0.145, 46, 150], [0.19, 60, 215], [0.245, 34, 105], [0.71, 40, 120], [0.755, 70, 235], [0.82, 50, 170], [0.87, 92, 320], [0.945, 58, 200]]) tower(x * W, w, h, '#1d0b2e');
  const bridge = (a, b, y) => { g.fillStyle = '#1d0b2e'; g.fillRect(a * W, base - y, (b - a) * W, 14); for (let x = a * W + 14; x < b * W - 10; x += 40) { g.beginPath(); g.moveTo(x, base - y + 14); g.lineTo(x + 6, base + 20); g.lineTo(x - 3, base + 20); g.fill(); } };
  bridge(0.10, 0.215, 96); bridge(0.775, 0.885, 108);
  range(8, base + 30, H * 0.10, '#16091f');
  const haze = g.createLinearGradient(0, base - 170, 0, base + 60);
  haze.addColorStop(0, 'rgba(150,50,200,0)'); haze.addColorStop(1, 'rgba(176,64,226,.42)');
  g.globalCompositeOperation = 'source-atop'; g.fillStyle = haze; g.fillRect(0, 0, W, H);
  return c;
}

/** Black ground, thorn trees at both sides, and low violet fire. */
function ground(W, H) {
  const [c, g] = sheet(W, H), n = noise(31), r = random(77), y0 = H * 0.875;
  const line = (x) => y0 + 34 * (n(x / 210, 2, 4) - 0.5) * 2 + 14 * (n(x / 26, 7, 3) - 0.5) * 2 - 66 * Math.max(0, Math.abs(x / W - 0.5) * 2 - 0.45);
  const flame = (x, s, a) => {
    const y = line(x) + 8, gr = g.createLinearGradient(0, y - 74 * s, 0, y);
    gr.addColorStop(0, 'rgba(120,40,230,0)'); gr.addColorStop(0.55, `rgba(168,60,255,${0.55 * a})`); gr.addColorStop(1, `rgba(255,150,255,${0.9 * a})`);
    g.fillStyle = gr;
    for (let i = 0; i < 4; i++) { const q = x + (i - 1.5) * 13 * s, h = (34 + 40 * r()) * s, b = (r() - 0.5) * 20 * s; g.fill(smooth([[q - 7 * s, y], [q - 4 * s + b * 0.3, y - h * 0.5], [q + b, y - h, 1], [q + 6 * s + b * 0.4, y - h * 0.42], [q + 8 * s, y]])); }
  };
  g.globalCompositeOperation = 'lighter';
  for (let i = 0; i < 26; i++) { const x = (r() < 0.5 ? r() * 0.36 : 0.64 + r() * 0.36) * W; flame(x, 0.35 + 0.75 * r(), 0.22 + 0.34 * r()); }
  g.globalCompositeOperation = 'source-over';
  const limb = (x, y, a, len, w, depth) => { // a thorn tree: every branch bends, and ends in claws
    let px = x, py = y, turn = (r() - 0.5) * 0.16;
    for (let i = 0; i < 8; i++) {
      const qx = px + Math.cos(a) * len / 8, qy = py + Math.sin(a) * len / 8, w0 = w * (1 - 0.62 * i / 8), w1 = w * (1 - 0.62 * (i + 1) / 8), s = Math.sin(a), k = Math.cos(a);
      g.fillStyle = INK; g.beginPath(); g.moveTo(px - s * w0, py + k * w0); g.lineTo(qx - s * w1, qy + k * w1); g.lineTo(qx + s * w1, qy - k * w1); g.lineTo(px + s * w0, py - k * w0); g.fill();
      g.beginPath(); g.arc(qx, qy, w1, 0, 7); g.fill();
      if (r() < 0.55 && w > 2) { const t = a + (r() < 0.5 ? 1 : -1) * 1.2, z = 1 + 9 / w0; g.beginPath(); g.moveTo(px - k * w0, py - s * w0); g.lineTo(px + Math.cos(t) * w0 * (1 + z * 0.5), py + Math.sin(t) * w0 * (1 + z * 0.5)); g.lineTo(px + k * w0, py + s * w0); g.fill(); }
      px = qx; py = qy; a += turn + (r() - 0.5) * 0.34; turn *= 1.12;
    }
    if (depth > 0) for (let i = 0, m = depth > 2 ? 2 : 2 + (r() > 0.6); i < m; i++) limb(px, py, a + (i - (m - 1) / 2) * (0.85 + 0.5 * r()) + (r() - 0.5) * 0.3, len * (0.60 + 0.2 * r()), w * 0.40, depth - 1);
  };
  limb(W * 0.018, line(W * 0.018) + 30, -1.32, 330, 30, 4);
  limb(W * 0.135, line(W * 0.135) + 26, -1.75, 170, 13, 3);
  limb(W * 0.985, line(W * 0.985) + 30, -1.86, 350, 32, 4);
  limb(W * 0.90, line(W * 0.90) + 26, -1.36, 150, 11, 3);
  g.beginPath(); g.moveTo(0, H);
  for (let x = 0; x <= W; x += 4) g.lineTo(x, line(x));
  g.lineTo(W, H); g.fillStyle = INK; g.fill();
  for (let i = 0; i < 46; i++) { const x = r() * W, y = line(x) + 6, s = 5 + 24 * r() ** 2, l = (r() - 0.5) * s; g.beginPath(); g.moveTo(x - s * 0.5, y); g.lineTo(x + l, y - s * (0.7 + r())); g.lineTo(x + s * 0.6, y); g.fill(); }
  // light from the ring on every edge that looks up and inward
  const [e, eg] = sheet(W, H);
  eg.drawImage(c, 0, 0); eg.globalCompositeOperation = 'destination-out'; eg.drawImage(c, 0, 2.4); eg.globalCompositeOperation = 'source-in';
  const gr = eg.createRadialGradient(W / 2, H * 0.46, 60, W / 2, H * 0.46, W * 0.62);
  gr.addColorStop(0, 'rgba(255,120,220,.95)'); gr.addColorStop(0.55, 'rgba(170,70,255,.75)'); gr.addColorStop(1, 'rgba(120,50,220,.38)');
  eg.fillStyle = gr; eg.fillRect(0, 0, W, H);
  g.drawImage(e, 0, 0);
  return c;
}

/** One wide stroke of a dry brush: the shape of the panels that cut across the page. White is kept. */
function brush(W = 1400, H = 420) {
  const [c, g] = sheet(W, H), n = noise(41), r = random(19);
  g.fillStyle = '#fff';
  for (let i = 0; i < 210; i++) { // the hairs of the brush, each with its own start, end and gaps
    const y = H * (0.10 + 0.80 * (i / 210)), edge = Math.min(i, 209 - i) / 105;
    const from = W * (0.10 * r() ** 2 + 0.05 * (1 - edge) * n(i / 7, 3)), to = W * (1 - 0.12 * r() ** 2 - 0.06 * (1 - edge) * n(i / 9, 8));
    const thick = 1.6 + 3.4 * n(i / 5, 1);
    g.beginPath();
    g.moveTo(from, y);
    for (let x = from; x <= to; x += 9) g.lineTo(x, y + 7 * (n(x / 260, i / 40, 3) - 0.5) - (x / W - 0.5) * H * 0.10 - thick);
    for (let x = to; x >= from; x -= 9) g.lineTo(x, y + 7 * (n(x / 260, i / 40, 3) - 0.5) - (x / W - 0.5) * H * 0.10 + thick);
    g.fill();
  }
  g.globalCompositeOperation = 'destination-out'; // dry spots toward the end of the stroke
  for (let i = 0; i < 90; i++) { const x = W * (0.55 + 0.45 * r()), y = H * r(), l = 40 + 190 * r(), q = 0.5 + 1.7 * r(); g.fillRect(x, y - (x / W - 0.5) * H * 0.1, l, q); }
  return c;
}

window.paint = { sky, ruins, ground, brush, sheet, smooth, random, noise, INK, PLUM, VIOLET, MAGENTA, EMBER, GOLD };
