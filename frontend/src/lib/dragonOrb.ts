/**
 * The dragon ring in real 3D (WebGL2): the page's living centre.
 *
 * Same creature as the desktop orb (src/ultron/orb_dragon.py), built here as a solid
 * model: a plated body with twelve burning cores, blades, horns, teeth and a jaw that
 * moves. Its own heart lights it from the inside. It turns freely while idle, faces you
 * when it listens or speaks, and moves with your voice and its own.
 *
 * Lostvayne is Meliodas's sword, so the ring is the Dragon's Sin of Wrath and works like it:
 * using tools it splits into four ghost clones (Physical Clones), hard thinking turns its
 * heart to black fire (Hellblaze), and interrupting it sets off a shockwave (Full Counter).
 */
import { hueMatrix } from './look';
import type { OrbState } from './orbStates';

const TAU = Math.PI * 2;
const LINKS = 11;
const FIRST = (27 * Math.PI) / 180;
const STEP = (27.2 * Math.PI) / 180;
const TAIL = 10.66;
const CAMERA = 4.6;
export const FLOATS = 12; // position 3, normal 3, part / link / flat / kind, uv 2

export type V3 = readonly [number, number, number];
type V2 = readonly [number, number];
const add = (a: V3, b: V3, k = 1): V3 => [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k];
const cross = (a: V3, b: V3): V3 => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const unit = (a: V3): V3 => {
  const n = Math.hypot(...a) || 1;
  return [a[0] / n, a[1] / n, a[2] / n];
};
const onRing = (a: number, r: number, z = 0): V3 => [Math.sin(a) * r, Math.cos(a) * r, z];

// Which skeleton a point follows, and what it is made of.
const BODY = 0, SKULL = 1, JAW = 2;
const SKIN = 0, CORE = 1, EYE = 2, HORN = 3;

/** Cut a simple polygon into triangles (ear clipping). */
export function triangulate(p: readonly V2[]): number[] {
  const area = p.reduce((s, [x, y], i) => s + x * p[(i + 1) % p.length][1] - p[(i + 1) % p.length][0] * y, 0);
  const idx = p.map((_, i) => (area > 0 ? i : p.length - 1 - i));
  const side = (a: V2, b: V2, c: V2) => (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
  const out: number[] = [];
  for (let guard = 0; idx.length > 3 && guard < 500; guard++) {
    for (let i = 0; i < idx.length; i++) {
      const [a, b, c] = [idx[(i + idx.length - 1) % idx.length], idx[i], idx[(i + 1) % idx.length]];
      if (side(p[a], p[b], p[c]) <= 0) continue;
      if (idx.some((k) => k !== a && k !== b && k !== c && side(p[a], p[b], p[k]) >= 0 && side(p[b], p[c], p[k]) >= 0 && side(p[c], p[a], p[k]) >= 0)) continue;
      out.push(a, b, c);
      idx.splice(i, 1);
      break;
    }
  }
  return idx.length === 3 ? [...out, ...idx] : out;
}

/** The whole creature as plain triangles. */
export function buildDragon(): Float32Array {
  const out: number[] = [];
  const vert = (p: V3, n: V3, part: number, link: number, flat: number, kind: number, u: number, v: number) =>
    out.push(p[0], p[1], p[2], n[0], n[1], n[2], part, link, flat, kind, u, v);

  /** A curved blade: a diamond section along a bend, ending in a point. */
  const blade = (p0: V3, p1: V3, p2: V3, side: V3, thick: V3, part: number, link: number) => {
    const n = 6;
    const ring = (i: number): V3[] => {
      const t = i / n;
      const c = [0, 1, 2].map((k) => (1 - t) ** 2 * p0[k] + 2 * t * (1 - t) * p1[k] + t * t * p2[k]) as unknown as V3;
      const w = (1 - t) ** 0.85;
      return [add(c, side, w), add(c, thick, w), add(c, side, -w), add(c, thick, -w)];
    };
    for (let i = 0; i < n; i++) {
      const [a, b] = [ring(i), ring(i + 1)];
      for (let j = 0; j < 4; j++) {
        const q = [a[j], a[(j + 1) % 4], b[(j + 1) % 4], b[j]];
        const face = unit(cross(add(q[1], q[0], -1), add(q[3], q[0], -1)));
        for (const k of [0, 1, 2, 0, 2, 3]) vert(q[k], face, part, link, 1, HORN, (i + (k > 1 ? 1 : 0)) / n, j / 4);
      }
    }
  };

  /** A glowing disc (core or eye) lying on the surface. */
  const disc = (c: V3, n: V3, r: number, part: number, link: number, kind: number) => {
    const s = unit(cross(n, Math.abs(n[1]) < 0.9 ? [0, 1, 0] : [1, 0, 0]));
    const up = cross(s, n);
    for (const [x, y] of [[-1, -1], [1, -1], [1, 1], [-1, -1], [1, 1], [-1, 1]]) vert(add(add(c, s, x * r), up, y * r), n, part, link, 0, kind, x, y);
  };

  // -- the body: one tube along the ring, swelling at every link
  const thickness = (s: number) => {
    if (s < 0) return 0.168 + (0.185 - 0.168) * (-s / 0.9);
    const w = (0.168 - 0.0066 * s) * (0.62 + 0.38 * Math.cos(Math.PI * s) ** 2);
    return s <= 10 ? w : w * Math.max(0.02, 1 - (s - 10) / (TAIL - 10));
  };
  const around = 20, along = 132;
  const tube = (i: number, j: number) => {
    const s = -0.9 + ((TAIL + 0.9) * i) / along;
    const phi = (TAU * j) / around;
    const e = onRing(FIRST + STEP * s, 1);
    const n: V3 = [e[0] * Math.cos(phi), e[1] * Math.cos(phi), Math.sin(phi)];
    return { p: add(e, n, thickness(s)), n, s, v: j / around };
  };
  for (let i = 0; i < along; i++)
    for (let j = 0; j < around; j++) {
      const q = [tube(i, j), tube(i + 1, j), tube(i + 1, j + 1), tube(i, j + 1)];
      for (const k of [0, 1, 2, 0, 2, 3]) vert(q[k].p, q[k].n, BODY, q[k].s, 0, SKIN, q[k].s, q[k].v);
    }
  for (let k = 0; k < LINKS; k++) {
    const a = FIRST + STEP * k;
    const w = 0.168 - 0.0066 * k;
    const tangent = unit([Math.cos(a), -Math.sin(a), 0]);
    const wide = (v: number): V3 => [tangent[0] * v, tangent[1] * v, 0];
    const outward = onRing(a, 1);
    blade(onRing(a - 0.02, 1 + w * 0.55), onRing(a + 0.01, 1 + w * 1.7), onRing(a + 0.17, 1 + w * 2.45), wide(w * 0.66), [0, 0, w * 0.26], BODY, k);
    if (k < 10) {
      const m = a + STEP / 2, u = w * 0.62;
      blade(onRing(m - 0.03, 1 + u * 0.7), onRing(m, 1 + u * 1.5), onRing(m + 0.09, 1 + u * 2.1), wide(u * 0.55), [0, 0, u * 0.24], BODY, k + 0.5);
    }
    blade(onRing(a, 1 - w * 0.6), onRing(a + 0.01, 1 - w * 1.3), onRing(a + 0.08, 1 - w * 1.65), wide(w * 0.42), [0, 0, w * 0.2], BODY, k);
    for (const way of [-1, 1]) {
      blade(onRing(a + 0.06, 1 + w * 0.72, way * w * 0.5), onRing(a + 0.11, 1 + w * 1.0, way * w * 1.35), onRing(a + 0.24, 1 + w * 1.35, way * w * 1.85), wide(w * 0.36), [outward[0] * w * 0.2, outward[1] * w * 0.2, 0], BODY, k);
      disc(onRing(a, 1, way * w * 1.01), [0, 0, way], w * 0.66, BODY, k, CORE);
    }
    disc(onRing(a, 1 - w * 1.0), [-outward[0], -outward[1], 0], w * 0.46, BODY, k, CORE);
    disc(onRing(a - 0.09, 1 + w * 0.98), onRing(a - 0.09, 1), w * 0.36, BODY, k, CORE);
  }

  // -- the head, in its own flat coordinates: x forward out of the mouth, y away from the ring
  const skull: V2[] = [
    [-0.62, -0.1], [-0.6, 0.15], [-0.5, 0.28], [-0.34, 0.35], [-0.12, 0.38], [0.12, 0.35], [0.36, 0.29], [0.6, 0.28],
    [0.78, 0.26], [0.93, 0.16], [0.94, 0.03], [0.78, 0.0], [0.5, 0.02], [0.24, 0.02], [0.04, -0.1], [-0.2, -0.24],
  ];
  const jaw: V2[] = [[-0.16, 0.06], [0.12, 0.0], [0.46, 0.02], [0.79, 0.03], [0.77, -0.08], [0.54, -0.16], [0.32, -0.18], [0.1, -0.2], [-0.12, -0.18]];
  for (const [shape, half, part] of [[skull, 0.18, SKULL], [jaw, 0.125, JAW]] as const) {
    const mid: V2 = [shape.reduce((s, p) => s + p[0], 0) / shape.length, shape.reduce((s, p) => s + p[1], 0) / shape.length];
    const slices = 12;
    const at = (i: number, j: number): V3 => {
      const z = -1 + (2 * i) / slices;
      const k = 0.24 + 0.76 * Math.sqrt(Math.max(0, 1 - z * z * 0.98));
      const p = shape[(j + shape.length) % shape.length];
      return [mid[0] + (p[0] - mid[0]) * (0.3 + 0.7 * k), mid[1] + (p[1] - mid[1]) * k, z * half];
    };
    for (let i = 0; i < slices; i++)
      for (let j = 0; j < shape.length; j++) {
        const q = [at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)];
        for (const k of [0, 1, 2, 0, 2, 3]) vert(q[k], [0, 0, 1], part, -1, 1, SKIN, q[k][0] * 3, q[k][1] * 1.5);
      }
    const cap = triangulate(shape);
    for (const end of [0, slices]) for (const j of cap) vert(at(end, j), [0, 0, end ? 1 : -1], part, -1, 1, SKIN, at(end, j)[0] * 3, at(end, j)[1] * 1.5);
  }
  const horn = (a: V3, b: V3, c: V3, w: number, part = SKULL) => {
    const dir = unit(add(c, a, -1));
    const side = unit(cross(dir, Math.abs(dir[2]) < 0.9 ? [0, 0, 1] : [0, 1, 0]));
    const flat = unit(cross(dir, side));
    blade(a, b, c, [side[0] * w, side[1] * w, side[2] * w], [flat[0] * w * 0.7, flat[1] * w * 0.7, flat[2] * w * 0.7], part, -1);
  };
  for (const way of [-1, 1]) {
    horn([-0.4, 0.22, way * 0.08], [-0.72, 0.3, way * 0.3], [-1.08, 0.68, way * 0.4], 0.095); // the great horns
    horn([-0.5, 0.06, way * 0.1], [-0.72, 0.04, way * 0.24], [-0.98, 0.2, way * 0.36], 0.065);
    horn([0.02, 0.27, way * 0.13], [-0.12, 0.36, way * 0.19], [-0.34, 0.47, way * 0.22], 0.05); // brow
    disc([-0.05, 0.13, way * 0.186], [0, 0, way], 0.125, SKULL, -1, EYE);
    for (const [x, len] of [[0.85, 0.17], [0.72, 0.1], [0.61, 0.085], [0.5, 0.09], [0.4, 0.07], [0.31, 0.06]] as const)
      horn([x, 0.04, way * 0.1], [x + 0.015, -len * 0.4, way * 0.105], [x - 0.015, -len, way * 0.1], 0.026);
    for (const [x, len] of [[0.73, 0.13], [0.6, 0.08], [0.48, 0.085], [0.37, 0.07], [0.27, 0.06]] as const)
      horn([x, 0.0, way * 0.075], [x + 0.015, len * 0.5, way * 0.085], [x - 0.01, len, way * 0.08], 0.024, JAW);
  }
  horn([-0.42, 0.26, 0], [-0.66, 0.36, 0], [-0.9, 0.66, 0], 0.075); // crest
  horn([-0.14, 0.32, 0], [-0.3, 0.44, 0], [-0.44, 0.64, 0], 0.06);
  horn([0.12, 0.3, 0], [0.04, 0.42, 0], [-0.03, 0.54, 0], 0.045);
  horn([0.68, 0.24, 0], [0.7, 0.36, 0], [0.63, 0.48, 0], 0.045); // on the nose
  horn([0.42, -0.14, 0], [0.42, -0.24, 0], [0.3, -0.36, 0], 0.05, JAW); // chin
  horn([0.0, -0.15, 0], [-0.02, -0.26, 0], [-0.14, -0.38, 0], 0.05, JAW);
  return Float32Array.from(out);
}

// ------------------------------------------------- the network between the heart and the ring
/**
 * Points in the space inside the ring, tied to their neighbours and to the twelve lights. `paths` are the ways a
 * bolt can take from the heart out to each light. Always the same for the same seed.
 */
export function buildWeb(seed = 7): { points: V3[]; edges: [number, number][]; paths: number[][] } {
  let state = seed * 9301 + 49297;
  const rand = () => (state = (state * 9301 + 49297) % 233280) / 233280;
  const points: V3[] = [[0, 0, 0]];
  for (const [count, radius, deep] of [[7, 0.27, 0.16], [12, 0.5, 0.2], [16, 0.74, 0.15]] as const)
    for (let i = 0; i < count; i++) {
      const a = (TAU * (i + 0.7 * (rand() - 0.5))) / count + radius * 3, r = radius * (0.86 + 0.28 * rand());
      points.push([Math.sin(a) * r, Math.cos(a) * r, (rand() - 0.5) * 2 * deep]);
    }
  const first = points.length;
  for (let k = 0; k < LINKS; k++) points.push(onRing(FIRST + STEP * k, 0.93));
  const far = (a: number, b: number) => Math.hypot(points[a][0] - points[b][0], points[a][1] - points[b][1], points[a][2] - points[b][2]);
  const seen = new Set<string>(), edges: [number, number][] = [];
  const tie = (a: number, b: number) => {
    const key = a < b ? `${a}-${b}` : `${b}-${a}`;
    if (a === b || seen.has(key) || (a >= first && b >= first)) return;
    seen.add(key);
    edges.push(a < b ? [a, b] : [b, a]);
  };
  for (let i = 0; i < points.length; i++) {
    const near = points.map((_, j) => j).filter((j) => j !== i && (i < first || j < first)).sort((p, q) => far(i, p) - far(i, q));
    for (const j of near.slice(0, i >= first ? 2 : i === 0 ? 7 : 3)) tie(i, j);
  }
  // the shortest way from the heart to every light, along the edges
  const next = points.map(() => [] as number[]);
  for (const [a, b] of edges) { next[a].push(b); next[b].push(a); }
  const cost = points.map(() => Infinity), from = points.map(() => -1), open = new Set([0]);
  cost[0] = 0;
  while (open.size) {
    const at = [...open].reduce((p, q) => (cost[q] < cost[p] ? q : p));
    open.delete(at);
    for (const j of next[at]) {
      const c = cost[at] + far(at, j) ** 1.4; // many short steps look more like lightning than one long one
      if (c < cost[j]) { cost[j] = c; from[j] = at; open.add(j); }
    }
  }
  const paths: number[][] = [];
  for (let k = 0; k < LINKS; k++) {
    const way: number[] = [];
    for (let at = first + k; at >= 0; at = from[at]) way.unshift(at);
    paths.push(way[0] === 0 ? way : [0, first + k]);
  }
  return { points, edges, paths };
}

// ------------------------------------------------------------------- how each state feels
const KEYS = ['speed', 'face', 'jaw', 'talk', 'heart', 'base', 'comet', 'amber', 'shells', 'voice', 'sparks', 'lid', 'glitch', 'hell', 'clones'] as const;
type Key = (typeof KEYS)[number];
type Look = Record<Key, number>;
const look = (p: Partial<Look>): Look => ({
  speed: 0.27, face: 0, jaw: 0.13, talk: 0, heart: 0.7, base: 0.5, comet: 0.32, amber: 0, shells: 0, voice: 0, sparks: 0.45, lid: 0.74, glitch: 0, hell: 0, clones: 0, ...p,
});
// speed: tumbling; face: 1 turns to you; base/comet: resting light and speed of the lights along
// its body; amber: red heats to gold; shells: listening; voice: speaking; hell: black fire;
// clones: how far its ghosts have split off.
export const LOOKS: Record<OrbState, Look> = {
  idle: look({}),
  wake: look({ face: 1, jaw: 0.3, heart: 1.2, base: 1, comet: 1.2, sparks: 1, lid: 1 }),
  listen: look({ face: 1, jaw: 0.18, heart: 0.9, base: 0.85, comet: 0.6, shells: 1, lid: 1 }),
  easy: look({ speed: 0.75, heart: 0.85, base: 0.35, comet: 1.1, amber: 0.45 }),
  normal: look({ speed: 1.05, heart: 0.95, base: 0.35, comet: 1.6, amber: 0.75, sparks: 0.7 }),
  hard: look({ speed: 1.5, jaw: 0.26, heart: 1.25, base: 0.45, comet: 2.6, hell: 1, sparks: 1, lid: 0.55 }),
  tool: look({ speed: 0.6, heart: 0.95, base: 0.4, comet: 1.4, amber: 0.45, clones: 1, sparks: 0.6 }),
  speak: look({ face: 1, jaw: 0.12, talk: 1, heart: 1, base: 0.8, comet: 0.8, voice: 1, sparks: 0.8, lid: 0.9 }),
  success: look({ face: 1, jaw: 0.1, heart: 1.25, base: 1, comet: 0.5, amber: 0.35, sparks: 1, lid: 0.85 }),
  error: look({ face: 1, jaw: 0.34, heart: 0.35, base: 0.3, comet: 0.2, sparks: 0.1, lid: 0.4, glitch: 1 }),
};

export type DragonFrame = {
  t: number; // seconds
  dt: number;
  state: OrbState;
  amp: number; // its own voice, 0..1
  listen: number; // yours
  sinceWake: number;
  sinceDone: number;
  sinceCounter?: number; // since you cut it off
  accent: string;
  pointer: readonly [number, number]; // -1..1 from the centre
  calm: boolean; // the system asks for less motion
  // For the small desktop widget, which has no dark page around it:
  vivid?: number; // stronger light, a highlight that wanders over the scales, glitter
  cloud?: number; // black smoke circling the ring
  storm?: number; // lightning in the smoke
  web?: number; // the network inside the ring
  scale?: number; // the dragon's size, to leave room for the smoke
  night?: number; // how far the violet of smoke and lightning is turned on the colour wheel, in degrees
  born?: number; // 0..1 while it comes to life; missing = by itself
};

// ------------------------------------------------------------------------------- shaders
const HEAD = `#version 300 es
precision highp float;
`;
const DRAGON_VS = `${HEAD}
layout(location=0) in vec3 aPos; layout(location=1) in vec3 aNrm; layout(location=2) in vec4 aInfo; layout(location=3) in vec2 aUv;
uniform mat3 uTurn; uniform vec3 uPlace; uniform float uT,uZoom,uGape,uTilt,uBorn,uSlither;
out vec3 vPos,vNrm; out vec2 vUv; flat out vec2 vKind; out float vLink;
vec2 rot(vec2 p,float a){float c=cos(a),s=sin(a);return vec2(p.x*c-p.y*s,p.x*s+p.y*c);}
void main(){
  vec3 p=aPos,n=aNrm; float link=aInfo.y;
  if(aInfo.x<.5){
    vec2 e=normalize(p.xy); float hold=smoothstep(-.9,.6,link);
    float grow=smoothstep(0.,1.,uBorn*13.5-link-1.);
    p=mix(vec3(e,0.),p,grow);
    p.xy+=e*.020*hold*sin(uT*1.5-link*1.15)*uSlither; p.z+=.05*hold*sin(uT*1.1-link*.9)*uSlither;
  }else{
    vec2 h=p.xy;
    if(aInfo.x>1.5){h=rot(h,-uGape*1.7);h.y-=.16;}
    h=rot(h,uTilt); float g=smoothstep(0.,.12,uBorn);
    p=vec3(-h.x*.66*g,1.03+h.y*.66*g,p.z*g*.95);
  }
  vPos=uTurn*p; vNrm=uTurn*n; vUv=aUv; vKind=vec2(aInfo.w,aInfo.z); vLink=link;
  float f=${CAMERA.toFixed(1)}/(${CAMERA.toFixed(1)}-vPos.z)*uZoom*.52;
  gl_Position=vec4(vPos.xy*f*uPlace.z+uPlace.xy,-vPos.z*.4,1.);
}`;
const CORE_FN = `
uniform float uCore[12]; uniform float uLid; uniform vec3 uAcc,uHot;
float coreAt(float link){return uCore[int(clamp(link+.5,0.,11.))];}
// light of a core or an eye at this point; a < 0 means outside its shape
vec4 lamp(float kind,vec2 uv,float link){
  if(kind<1.5){
    float r=length(uv),w=fwidth(r)*1.2,v=coreAt(link);
    float ring=smoothstep(.60-w,.60+w,r)*(1.-smoothstep(1.-w*2.,1.,r)),dot_=1.-smoothstep(.32-w,.32+w,r);
    return vec4(uAcc*ring*(.30+.95*v)+mix(uAcc,uHot,v)*dot_*(.35+1.1*v),r>1.?-1.:1.);
  }
  float h=uLid*.62*(1.-uv.x*uv.x),w=fwidth(uv.y)*1.5,inside=1.-smoothstep(h-w,h+w,abs(uv.y));
  float slit=smoothstep(.07,.13,abs(uv.x)+.10*abs(uv.y)/max(h,.02));
  vec3 iris=mix(uHot*1.25,uAcc,smoothstep(.1,.8,abs(uv.x)));
  return vec4(iris*inside*slit*1.25,inside<.02?-1.:1.);
}`;
const DRAGON_FS = `${HEAD}${CORE_FN}
in vec3 vPos,vNrm; in vec2 vUv; flat in vec2 vKind; in float vLink; out vec4 o;
uniform float uHeart,uRim,uVivid,uT;
void main(){
  if(vKind.x>.5&&vKind.x<2.5){vec4 l=lamp(vKind.x,vUv,vLink); if(l.a<0.)discard; o=vec4(l.rgb+vec3(.012,.004,.005),1.);return;}
  vec3 V=normalize(vec3(0.,0.,${CAMERA.toFixed(1)})-vPos);
  vec3 N=vKind.y>.5?normalize(cross(dFdx(vPos),dFdy(vPos))):normalize(vNrm);
  if(dot(N,V)<0.)N=-N;
  float bone=step(2.5,vKind.x),gloss=1.,glint=0.;
  if(bone<.5){ // overlapping scales
    vec2 g=vKind.y>.5?vUv*vec2(3.,7.):vec2(vUv.x*7.,vUv.y*10.); g.y+=.5*mod(floor(g.x),2.);
    vec2 c=fract(g)-vec2(0.,.5); float d=length(c*vec2(.95,1.)); gloss=smoothstep(.62,.40,d)*.75+.25;
    float id=fract(sin(dot(floor(g)+floor(vLink)*3.7,vec2(12.98,78.23)))*43758.5);
    glint=step(.55,id)*pow(max(sin(uT*(1.6+id*1.9)+id*60.),0.),26.)*gloss;
    N=normalize(N+.22*(c.y*cross(N,vec3(0.,0.,1.))-(.5-c.x)*.6*vec3(vPos.xy,0.))*step(d,.62));
  }
  float d=length(vPos); vec3 L=-vPos/max(d,.01);
  float inner=max(dot(N,L),0.)/(.35+d*d)*uHeart;
  float rim=pow(clamp(1.-dot(N,V),0.,1.),2.6);
  vec3 K=normalize(vec3(-.45+1.1*uVivid*sin(uT*1.15),.85-.5*uVivid*(1.-cos(uT*.8))*.5,.55)); float key=max(dot(N,K),0.);
  float spec=pow(max(dot(reflect(-K,N),V),0.),34.)*gloss;
  float hot=pow(max(dot(reflect(-L,N),V),0.),18.)*uHeart/(.4+d*d);
  float deep=clamp(.62+vPos.z*.42,.22,1.1);
  vec3 skin=mix(vec3(.034,.012,.013),vec3(.062,.030,.025),bone);
  vec3 col=skin*(1.+key*3.4*gloss)+uAcc*inner*.62*gloss+uAcc*rim*uRim*(.55+.45*gloss)+vec3(1.,.74,.62)*spec*.42+uHot*hot*.45;
  col+=bone*uAcc*pow(max(vUv.x,0.),2.5)*(.34+.5*uVivid);
  col+=uVivid*(skin*(1.4+key*5.)+uAcc*(.10+.34*key*gloss+rim*.85)+vec3(1.,.80,.58)*(spec*.85+glint*.95*(.3+key)));
  o=vec4(col*deep,1.);
}`;
const MASK_FS = `${HEAD}${CORE_FN}
in vec3 vPos,vNrm; in vec2 vUv; flat in vec2 vKind; in float vLink; out vec4 o;
void main(){vec3 e=vec3(0.); if(vKind.x>.5&&vKind.x<2.5){vec4 l=lamp(vKind.x,vUv,vLink); if(l.a<0.)discard; e=l.rgb;} o=vec4(e,1.);}`;
// a clone: only its outline and its lights, see-through
const GHOST_FS = `${HEAD}${CORE_FN}
in vec3 vPos,vNrm; in vec2 vUv; flat in vec2 vKind; in float vLink; out vec4 o; uniform float uGhost;
void main(){vec3 c; if(vKind.x>.5&&vKind.x<2.5){vec4 l=lamp(vKind.x,vUv,vLink); if(l.a<0.)discard; c=l.rgb*.8;}
 else{vec3 V=normalize(vec3(0.,0.,${CAMERA.toFixed(1)})-vPos),N=vKind.y>.5?normalize(cross(dFdx(vPos),dFdy(vPos))):normalize(vNrm);
  c=uAcc*(.05+.75*pow(clamp(1.-abs(dot(N,V)),0.,1.),1.7));}
 c*=uGhost; o=vec4(c,min(1.,max(c.r,max(c.g,c.b))));}`;
const QUAD_VS = `${HEAD} layout(location=0) in vec2 aPos; out vec2 vUv; void main(){vUv=aPos*.5+.5;gl_Position=vec4(aPos,0.,1.);}`;
const BLUR_FS = `${HEAD} in vec2 vUv; out vec4 o; uniform sampler2D uTex; uniform vec2 uStep;
void main(){vec4 s=texture(uTex,vUv)*.1964825;
 s+=(texture(uTex,vUv+uStep*1.4117647)+texture(uTex,vUv-uStep*1.4117647))*.2969069;
 s+=(texture(uTex,vUv+uStep*3.2941176)+texture(uTex,vUv-uStep*3.2941176))*.0944704;
 s+=(texture(uTex,vUv+uStep*5.1764706)+texture(uTex,vUv-uStep*5.1764706))*.0103814; o=s;}`;
const GLOW_FS = `${HEAD} in vec2 vUv; out vec4 o; uniform sampler2D uNear,uFar; uniform vec3 uAcc; uniform float uBack,uAura;
void main(){vec4 a=texture(uNear,vUv),b=texture(uFar,vUv);
 float edge=min(1.,min(min(vUv.x,1.-vUv.x),min(vUv.y,1.-vUv.y))*14.);
 vec3 c=uBack>.5?uAcc*(a.a*.62+b.a*vec3(.50,.36,.36))*uAura:a.rgb*.55+b.rgb*.9; c*=edge;
 o=vec4(c,min(1.,max(c.r,max(c.g,c.b))));}`;
const HEART_VS = `${HEAD} layout(location=0) in vec2 aPos; uniform float uSize; out vec2 vP; void main(){vP=aPos;gl_Position=vec4(aPos*uSize,0.,1.);}`;
const HEART_FS = `${HEAD} in vec2 vP; out vec4 o; uniform float uT,uHeart,uPulse,uHell; uniform vec3 uAcc,uHot;
float h(vec2 p){return fract(sin(dot(p,vec2(41.3,289.1)))*43758.5);}
float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x),f.y);}
float fbm(vec2 p){return n(p)*.55+n(p*2.1+7.)*.28+n(p*4.3-3.)*.17;}
void main(){
  float r=length(vP); if(r>1.)discard;
  vec2 q=vP*2.6+vec2(0.,-uT*.9); float w=fbm(q+1.6*vec2(fbm(q*1.3+uT*.25),fbm(q*1.3-uT*.2)));
  float R=.34+.20*uPulse, body=1.-smoothstep(R*.15,R*(1.15+.9*(w-.5)),r*(1.-.10*vP.y));
  float halo=exp(-r*r*7.)*.55*(1.-r);
  vec3 c=uAcc*(body*(.45+.9*w)+halo)+uHot*pow(body,2.2)*(.35+.95*w)+vec3(1.,.95,.85)*pow(body,7.)*.5*uPulse;
  float a=max(c.r,max(c.g,c.b))*uHeart;
  // black fire: dark inside, burning only along its edges
  float rim=pow(clamp(body*(1.-body)*4.,0.,1.),1.4); vec3 blaze=mix(uAcc*.8,vec3(.30,.02,.62),.55);
  vec3 d=blaze*(rim*(.20+1.25*w*w)+halo*.45)+vec3(1.,.55,.75)*pow(rim,8.)*w*w*.45;
  c=mix(c,d,uHell); a=mix(a,max(smoothstep(.10,.55,body),max(d.r,d.b)),uHell);
  float fade=1.-smoothstep(.8,1.,r); c*=uHeart*fade; o=vec4(c,clamp(max(a*fade,max(c.r,max(c.g,c.b))),0.,1.));
}`;
// when lightning strikes, for the smoke and the bolts alike. x: how bright now, y: its number, z: seconds since
const STRIKE_FN = `
float sh(vec2 p){return fract(sin(dot(p,vec2(27.17,91.73)))*15731.7);}
vec3 strike(float t,float slot,float storm){
  float len=1.45+slot*.62,j=floor(t/len),s=sh(vec2(j,slot*5.3+1.)),age=fract(t/len)*len-.08-.6*sh(vec2(j,slot+8.));
  if(age<0.||s>.18+.82*storm)return vec3(0.,s,-1.);
  return vec3(exp(-age*6.)*(.82+.18*cos(age*70.))*min(1.,storm*1.6),s,age);
}`;
// the bolts: jagged, branched, either along the ring of smoke or from the smoke into the heart
const STORM_FS = `${HEAD}${STRIKE_FN} in vec2 vUv; out vec4 o; uniform float uT,uStorm,uSize,uFine; uniform vec3 uAcc; uniform mat3 uNight;
float zig(float x,float s){float v=0.,a=1.;for(int i=0;i<5;i++){float k=floor(x),f=x-k;v+=a*(mix(sh(vec2(k,s)),sh(vec2(k+1.,s)),f)-.5);x*=2.13;a*=.56;s+=7.3;}return v;}
float line(float d,float w){return w/(abs(d)+w*.7);}
float along(vec2 p,float s,float age){ // an arc through the smoke
  float r=length(p),span=1.9+1.9*sh(vec2(s,3.)),a=mod(atan(p.y,p.x)-6.2832*sh(vec2(s,1.)),6.2832);
  float grown=span*min(1.,age/.05+.35),ends=smoothstep(0.,.06,a)*(1.-smoothstep(grown-.05,grown,a));
  float R=uSize-.05+.10*sin(a*1.3+s*40.),l=line(r-R-.115*zig(a*4.6,s*91.),uFine)*ends;
  for(int i=0;i<3;i++){ // branches leave it outward or inward
    float k=float(i),b=span*(.18+.28*k+.1*sh(vec2(s,k+20.))),way=sh(vec2(s,k+30.))>.4?1.:-1.,out_=(r-R)*way,reach=.10+.13*sh(vec2(s,k+40.));
    float bend=b+out_*1.5+.17*zig(out_*17.+k*5.,s*37.+k)/max(r,.2);
    l+=.6*line((a-bend)*r,uFine*.7)*step(0.,out_)*(1.-smoothstep(reach*.5,reach,out_))*step(b,grown);
  }
  return l;
}
float inward(vec2 p,float s,float age){ // from the smoke into the heart
  float A=6.2832*sh(vec2(s,2.)); vec2 d=vec2(cos(A),sin(A)); float x=dot(p,d),y=dot(p,vec2(-d.y,d.x)),from=uSize+.02,to=mix(from,.10,min(1.,age/.06+.2));
  float w=smoothstep(.04,.16,from-x)*smoothstep(.02,.12,x-.05);
  return line(y-.13*zig(x*7.5,s*53.)*w,uFine)*step(to,x)*(1.-smoothstep(from-.03,from,x));
}
void main(){
  vec2 p=vUv*2.-1.; float r=length(p); vec3 c=vec3(0.);
  for(int i=0;i<2;i++){
    vec3 k=strike(uT,float(i),uStorm); if(k.x<.012)continue;
    float s=k.y*7.+float(i),l=sh(vec2(s,6.))>.36?along(p,s,k.z):inward(p,s,k.z); l*=k.x;
    c+=vec3(1.,.97,1.)*smoothstep(.40,.95,l)+mix(max(uNight*vec3(.62,.34,1.),0.),uAcc,.32)*(pow(l,1.25)*.85+l*.07);
  }
  c*=smoothstep(.99,.88,r); o=vec4(c,clamp(max(c.r,max(c.g,c.b)),0.,1.));
}`;
// black smoke that circles the ring: dark inside, burning along its edges; uFront: the part passing before the dragon
const CLOUD_FS = `${HEAD}${STRIKE_FN} in vec2 vUv; out vec4 o; uniform float uT,uCloud,uFront,uSize,uStorm; uniform vec3 uAcc,uHot; uniform mat3 uNight;
float h(vec2 p){return fract(sin(dot(p,vec2(41.3,289.1)))*43758.5);}
float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x),f.y);}
float fbm(vec2 p){return n(p)*.52+n(p*2.03+7.)*.27+n(p*4.1-3.)*.14+n(p*8.3+1.)*.07;}
vec2 rot(vec2 p,float a){float c=cos(a),s=sin(a);return vec2(p.x*c-p.y*s,p.x*s+p.y*c);}
float smoke(vec2 p,float r,float a){
  float spin=1.7*log(max(r,.05));
  vec2 q=rot(p,uT*.62+spin)*3.1,k=rot(p,uT*.94+spin*1.3)*4.6+11.;
  float w=fbm(q+.9*fbm(k)),mass=.60+.40*sin(a+uT*1.25)+.16*sin(2.*a+uT*1.9);
  float ring=exp(-pow((r-uSize)/(.115+.075*mass),2.));
  return ring*(.35+.95*mass)*smoothstep(.30,.72,w+.20*ring);
}
void main(){
  vec2 p=vUv*2.-1.; float r=length(p); if(r>.995)discard; float a=atan(p.y,p.x);
  float d=smoke(p,r,a); vec2 toward=-p/max(r,.01)*.055; float lit=clamp((d-smoke(p+toward,r-.055,a))*1.6+.12,0.,1.);
  float pass=smoothstep(-.35,.75,sin(a+uT*1.25+1.9)); d*=mix(1.,pass*.80,uFront)*uCloud*smoothstep(.995,.86,r);
  float body=clamp(d*1.5,0.,.95),edge=body*(1.-body)*4.;
  vec3 s0=strike(uT,0.,uStorm),s1=strike(uT,1.,uStorm); // lit from within
  float bolt=s0.x*(.35+.65*smoothstep(-.2,1.,cos(a-6.2832*sh(vec2(s0.y*7.,1.))-1.)))+s1.x*(.35+.65*smoothstep(-.2,1.,cos(a-6.2832*sh(vec2(s1.y*7.+1.,1.))-1.)));
  vec3 c=vec3(.020,.008,.016)*body+mix(uAcc,max(uNight*vec3(.50,.10,.80),0.),.62)*edge*(.10+.66*lit)+uHot*edge*lit*lit*.30+mix(uHot,max(uNight*vec3(.62,.30,1.),0.),.72)*bolt*(edge*.50+body*.16);
  o=vec4(c,clamp(max(body,max(c.r,max(c.g,c.b))),0.,1.));
}`;
const HOOP_VS = `${HEAD} layout(location=0) in vec2 aPos; uniform mat3 uTurn; uniform float uRadius,uThick,uZoom,uWave,uT,uWaves; out float vA; out float vZ;
void main(){float a=aPos.x*${TAU.toFixed(6)};
  float r=uRadius+uWave*(sin(a*uWaves+uT*9.)*.6+sin(a*floor(uWaves*1.7+1.)-uT*13.)*.4);
  vec3 p=uTurn*vec3(cos(a)*r,sin(a)*r,0.); vec3 q=uTurn*vec3(cos(a+.01)*r,sin(a+.01)*r,0.);
  float f=${CAMERA.toFixed(1)}/(${CAMERA.toFixed(1)}-p.z)*uZoom*.52; vec2 d=normalize(q.xy-p.xy+1e-5);
  vA=aPos.x; vZ=p.z; gl_Position=vec4(p.xy*f+vec2(-d.y,d.x)*aPos.y*uThick,-p.z*.4,1.);}`;
const HOOP_FS = `${HEAD} in float vA,vZ; out vec4 o; uniform vec3 uCol; uniform float uGaps,uV;
void main(){float k=(uGaps>0.?smoothstep(.10,.13,fract(vA*uGaps)):1.)*uV*(.55+.45*vZ); vec3 c=uCol*max(k,0.); o=vec4(c,min(1.,max(c.r,max(c.g,c.b))));}`;
const SPARK_VS = `${HEAD} layout(location=0) in vec4 aSeed; uniform mat3 uTurn; uniform float uT,uZoom,uSparks,uPx,uBurst; out float vL;
void main(){float u=fract(uT*(.10+.16*aSeed.x)+aSeed.y); float a=aSeed.z*${TAU.toFixed(6)};
  vec3 p=uTurn*vec3(sin(a)*(1.+.1*aSeed.w),cos(a)*(1.+.1*aSeed.w),(aSeed.x-.5)*.2);
  p.y+=u*(.35+.45*aSeed.w); p.x+=.10*sin(u*7.+aSeed.w*20.)*u; p.xy*=1.+uBurst*.55*aSeed.x;
  float f=${CAMERA.toFixed(1)}/(${CAMERA.toFixed(1)}-p.z)*uZoom*.52; vL=sin(3.1416*u)*step(aSeed.w,uSparks);
  gl_Position=vec4(p.xy*f,-p.z*.4,1.); gl_PointSize=uPx*(1.2+2.6*aSeed.x)*(1.-.6*u);}`;
const SPARK_FS = `${HEAD} in float vL; out vec4 o; uniform vec3 uHot; void main(){float r=length(gl_PointCoord-.5)*2.; vec3 c=uHot*vL*exp(-r*r*3.2)*smoothstep(1.,.7,r); o=vec4(c,max(c.r,max(c.g,c.b)));}`;

// one line of the network per quad: from a to b, with light running outward; uBolt: a jagged discharge along it
const WEB_VS = `${HEAD}
layout(location=0) in vec2 aPos; layout(location=1) in vec3 aFrom; layout(location=2) in vec3 aTo; layout(location=3) in vec2 aLight;
uniform mat3 uTurn; uniform float uZoom,uThick,uT,uBolt; out float vX,vY,vR,vL,vZ;
vec3 sway(vec3 p){float r=length(p.xy);return p+vec3(sin(uT*.9+p.y*7.),cos(uT*.8+p.x*7.),sin(uT*1.1+p.x*5.+p.y*4.))*.022*smoothstep(.05,.3,r)*(1.-smoothstep(.80,.92,r));}
void main(){
  vec3 a=uTurn*sway(aFrom),b=uTurn*sway(aTo); float x=aPos.x,fa=${CAMERA.toFixed(1)}/(${CAMERA.toFixed(1)}-a.z)*uZoom*.52,fb=${CAMERA.toFixed(1)}/(${CAMERA.toFixed(1)}-b.z)*uZoom*.52;
  vec2 p=a.xy*fa,q=b.xy*fb,d=normalize(q-p+1e-5); vec2 at=mix(p,q,x)+vec2(-d.y,d.x)*aPos.y*uThick*(1.+3.*uBolt); at+=d*(x*2.-1.)*uThick*.5;
  vX=x*length(q-p); vY=aPos.y; vR=mix(length(aFrom.xy),length(aTo.xy),x); vL=mix(aLight.x,aLight.y,x); vZ=mix(a.z,b.z,x);
  gl_Position=vec4(at,-mix(a.z,b.z,x)*.4,1.);
}`;
const WEB_FS = `${HEAD}${STRIKE_FN} in float vX,vY,vR,vL,vZ; out vec4 o; uniform vec3 uAcc,uHot; uniform mat3 uNight; uniform float uT,uWeb,uBolt,uFlow,uBorn;
float zig(float x,float s){float v=0.,a=1.;for(int i=0;i<4;i++){float k=floor(x),f=x-k;v+=a*(mix(sh(vec2(k,s)),sh(vec2(k+1.,s)),f)-.5);x*=2.2;a*=.55;s+=5.1;}return v;}
void main(){
  vec3 violet=max(uNight*vec3(.62,.34,1.),0.),c;
  if(uBolt>0.){float y=vY-.75*zig(vX*26.,floor(uT*22.)*.37+vL),l=.16/(abs(y)+.10)*smoothstep(1.,.55,abs(vY)); c=(vec3(1.,.96,1.)*smoothstep(.5,1.2,l)+violet*l*.55)*uBolt;}
  else{
    float core=exp(-vY*vY*5.),wave=fract(vR*1.05-uT*uFlow),pulse=exp(-wave*7.)+.6*exp(-fract(vR*1.05-uT*uFlow*.63+.45)*9.);
    c=(mix(uAcc,violet,.45+.35*vR)*(.34+.16*vZ)+mix(uHot,violet,vR)*pulse*(.35+.65*vL))*core*uWeb*smoothstep(0.,.18,uBorn*1.25-vR);
  }
  o=vec4(c,clamp(max(c.r,max(c.g,c.b)),0.,1.));
}`;

// ------------------------------------------------------------------------------ rotation
type Q = [number, number, number, number]; // w x y z
const qAxis = (x: number, y: number, z: number, a: number): Q => {
  const n = Math.hypot(x, y, z), s = Math.sin(a / 2) / n;
  return [Math.cos(a / 2), x * s, y * s, z * s];
};
const qMul = (a: Q, b: Q): Q => [
  a[0] * b[0] - a[1] * b[1] - a[2] * b[2] - a[3] * b[3],
  a[0] * b[1] + a[1] * b[0] + a[2] * b[3] - a[3] * b[2],
  a[0] * b[2] - a[1] * b[3] + a[2] * b[0] + a[3] * b[1],
  a[0] * b[3] + a[1] * b[2] - a[2] * b[1] + a[3] * b[0],
];
const qToward = (a: Q, b: Q, k: number): Q => {
  const s = a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3] < 0 ? -1 : 1;
  const r = a.map((v, i) => v + (b[i] * s - v) * k) as Q;
  const n = Math.hypot(...r) || 1;
  return r.map((v) => v / n) as Q;
};
/** Column-major 3x3 for the shaders. */
const qMat = ([w, x, y, z]: Q) =>
  new Float32Array([
    1 - 2 * (y * y + z * z), 2 * (x * y + w * z), 2 * (x * z - w * y),
    2 * (x * y - w * z), 1 - 2 * (x * x + z * z), 2 * (y * z + w * x),
    2 * (x * z + w * y), 2 * (y * z - w * x), 1 - 2 * (x * x + y * y),
  ]);

const rgb = (hex: string): V3 => {
  const n = parseInt(hex.replace('#', '').slice(0, 6), 16);
  return [((n >> 16) & 255) / 255, ((n >> 8) & 255) / 255, (n & 255) / 255];
};
const mix = (a: V3, b: V3, k: number): V3 => [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k];

type Program = { p: WebGLProgram; u: (name: string) => WebGLUniformLocation | null };
type Target = { fb: WebGLFramebuffer; tex: WebGLTexture; depth: WebGLRenderbuffer | null; size: number };

export class DragonOrb {
  private programs: Record<'dragon' | 'mask' | 'ghost' | 'blur' | 'glow' | 'heart' | 'hoop' | 'spark' | 'cloud' | 'storm' | 'web', Program>;
  private vao: Record<'dragon' | 'quad' | 'hoop' | 'spark' | 'web', WebGLVertexArrayObject>;
  private lines = 0; // corners of the network's lines
  private bolts: [number, number][] = []; // for each light: where its way begins in the buffer, and how long it is
  private count: Record<'dragon' | 'hoop' | 'spark', number>;
  private buffers: WebGLBuffer[] = [];
  private targets: Target[] = [];
  private size = 0;
  private lost = false;
  private now: Look = { ...LOOKS.idle };
  private q: Q = [1, 0, 0, 0];
  private free = 0; // angle of the free tumble; 0 faces you
  private wasFacing = true;
  private lap = 0;
  private born = 0;
  private blink = 0;

  static create(canvas: HTMLCanvasElement): DragonOrb | null {
    // A canvas keeps its first kind of context, so prove it works on a spare one first.
    const open = (c: HTMLCanvasElement) => c.getContext('webgl2', { alpha: true, antialias: true, premultipliedAlpha: true, powerPreference: 'low-power' });
    try {
      const spare = document.createElement('canvas');
      spare.width = spare.height = 32;
      const g = open(spare);
      if (!g) return null;
      new DragonOrb(spare, g).dispose();
      g.getExtension('WEBGL_lose_context')?.loseContext();
      const gl = open(canvas);
      return gl ? new DragonOrb(canvas, gl) : null;
    } catch (e) {
      console.warn('[lostvayne] 3D dragon unavailable:', e);
      return null;
    }
  }

  private constructor(canvas: HTMLCanvasElement, private gl: WebGL2RenderingContext) {
    canvas.addEventListener('webglcontextlost', (e) => {
      e.preventDefault();
      this.lost = true;
    });
    const make = (vs: string, fs: string): Program => {
      const p = gl.createProgram()!;
      for (const [type, src] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]] as const) {
        const s = gl.createShader(type)!;
        gl.shaderSource(s, src);
        gl.compileShader(s);
        if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s) || 'shader');
        gl.attachShader(p, s);
        gl.deleteShader(s);
      }
      gl.linkProgram(p);
      if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p) || 'link');
      const seen = new Map<string, WebGLUniformLocation | null>();
      return { p, u: (n) => seen.get(n) ?? (seen.set(n, gl.getUniformLocation(p, n)), seen.get(n)!) };
    };
    this.programs = {
      dragon: make(DRAGON_VS, DRAGON_FS), mask: make(DRAGON_VS, MASK_FS), ghost: make(DRAGON_VS, GHOST_FS), blur: make(QUAD_VS, BLUR_FS), glow: make(QUAD_VS, GLOW_FS),
      heart: make(HEART_VS, HEART_FS), hoop: make(HOOP_VS, HOOP_FS), spark: make(SPARK_VS, SPARK_FS), cloud: make(QUAD_VS, CLOUD_FS), storm: make(QUAD_VS, STORM_FS), web: make(WEB_VS, WEB_FS),
    };
    const mesh = (data: Float32Array, layout: number[]) => {
      const vao = gl.createVertexArray()!;
      const buf = gl.createBuffer()!;
      this.buffers.push(buf);
      gl.bindVertexArray(vao);
      gl.bindBuffer(gl.ARRAY_BUFFER, buf);
      gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
      const stride = layout.reduce((a, b) => a + b, 0) * 4;
      let at = 0;
      layout.forEach((n, i) => {
        gl.enableVertexAttribArray(i);
        gl.vertexAttribPointer(i, n, gl.FLOAT, false, stride, at);
        at += n * 4;
      });
      gl.bindVertexArray(null);
      return vao;
    };
    const dragon = buildDragon();
    const hoop: number[] = [];
    for (let i = 0; i <= 160; i++) hoop.push(i / 160, -1, i / 160, 1);
    let r = 7;
    const rnd = () => (r = (r * 16807) % 2147483647) / 2147483647;
    const spark = Float32Array.from({ length: 70 * 4 }, rnd);
    // the network: six corners for every line, and the same again for every bolt from the heart to a light
    const { points, edges, paths } = buildWeb();
    const web: number[] = [];
    const line = (a: number, b: number, light: number) => {
      for (const [x, y] of [[0, -1], [1, -1], [1, 1], [0, -1], [1, 1], [0, 1]]) web.push(x, y, ...points[a], ...points[b], light, light);
    };
    for (const [a, b] of edges) line(a, b, rnd());
    this.lines = edges.length * 6;
    this.bolts = paths.map((way) => {
      const from = web.length / 10;
      for (let i = 1; i < way.length; i++) line(way[i - 1], way[i], i * 1.7);
      return [from, web.length / 10 - from];
    });
    this.vao = {
      dragon: mesh(dragon, [3, 3, 4, 2]), quad: mesh(new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), [2]),
      hoop: mesh(Float32Array.from(hoop), [2]), spark: mesh(spark, [4]), web: mesh(Float32Array.from(web), [2, 3, 3, 2]),
    };
    this.count = { dragon: dragon.length / FLOATS, hoop: hoop.length / 2, spark: 70 };
  }

  get contextLost() {
    return this.lost || this.gl.isContextLost();
  }

  private resize(size: number) {
    const gl = this.gl;
    this.dropTargets();
    this.size = size;
    const target = (n: number, withDepth: boolean): Target => {
      const tex = gl.createTexture()!;
      gl.bindTexture(gl.TEXTURE_2D, tex);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, n, n, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
      for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]])
        gl.texParameteri(gl.TEXTURE_2D, k, v);
      const fb = gl.createFramebuffer()!;
      gl.bindFramebuffer(gl.FRAMEBUFFER, fb);
      gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
      let depth: WebGLRenderbuffer | null = null;
      if (withDepth) {
        depth = gl.createRenderbuffer()!;
        gl.bindRenderbuffer(gl.RENDERBUFFER, depth);
        gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT16, n, n);
        gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, depth);
      }
      return { fb, tex, depth, size: n };
    };
    const near = Math.max(16, Math.round(size / 4)), far = Math.max(8, Math.round(size / 12));
    this.targets = [target(near, true), target(near, false), target(far, false), target(far, false)];
  }

  private dropTargets() {
    for (const t of this.targets) {
      this.gl.deleteFramebuffer(t.fb);
      this.gl.deleteTexture(t.tex);
      if (t.depth) this.gl.deleteRenderbuffer(t.depth);
    }
    this.targets = [];
  }

  render(f: DragonFrame) {
    const gl = this.gl;
    const S = gl.drawingBufferWidth;
    if (this.contextLost || S < 8) return;
    if (S !== this.size) this.resize(S);
    const dt = Math.min(0.1, Math.max(0, f.dt));

    // -- ease toward the state's look
    const want = LOOKS[f.state], k = 1 - Math.exp(-dt / 0.3), now = this.now;
    for (const key of KEYS) now[key] += (want[key] - now[key]) * k;
    this.born = f.born ?? (f.calm ? 1 : Math.min(1, this.born + dt / 1.7));
    this.lap += dt * now.comet;
    if (f.t > this.blink + 0.16) this.blink = f.t + 3 + 4 * Math.abs(Math.sin(f.t * 12.9));
    const lid = f.t > this.blink ? 0.08 : now.lid;

    // -- which way it is turned
    const facing = want.face > 0.5 || f.calm;
    if (!facing && this.wasFacing) this.free = 0; // the tumble starts from facing you
    this.wasFacing = facing;
    this.free += dt * now.speed;
    const { free: a, now: n } = this;
    const sway = f.calm ? 0 : 1;
    const target = facing
      ? qMul(qAxis(0, 1, 0, sway * (0.30 * Math.sin(f.t * 0.8) + f.pointer[0] * 0.45)), qAxis(1, 0, 0, sway * (0.12 * Math.sin(f.t * 1.1) + f.pointer[1] * 0.35) + 0.12 * f.amp))
      : qMul(qAxis(0, 1, 0, 2 * a), qMul(qAxis(1, 0, 0, a), qAxis(0, 0, 1, a))); // all three axes at once
    this.q = qToward(this.q, target, f.calm ? 1 : 1 - Math.exp(-dt / 0.28));
    if (n.glitch > 0.4 && sway && Math.sin(f.t * 31) > 0.75) this.q = qMul(qAxis(0, 0, 1, 0.09 * Math.sin(f.t * 57)), this.q);
    const turn = qMat(this.q);

    // -- colour and light
    const base = rgb(f.accent);
    const acc = mix(mix(base, mix(base, [1, 0.46, 0.03], 0.85), n.amber), [0.78, 0.03, 0.24], 0.55 * n.hell);
    const hot = mix(acc, [1, 0.86, 0.62], 0.72);
    const cut = f.sinceCounter ?? Infinity;
    const counter = Math.exp(-Math.max(0, cut) * 2.4);
    const wake = Math.max(counter, Math.exp(-Math.max(0, f.sinceWake) * 2.6)), done = Math.exp(-Math.max(0, f.sinceDone) * 2.2);
    const beat = 0.5 + 0.5 * Math.sin(f.t * 1.7);
    const pulse = Math.min(1.2, 0.35 * beat + 0.9 * f.amp + 0.5 * f.listen + 0.6 * wake + 0.4 * done);
    const zoom = (f.scale ?? 1) * (1 + 0.03 * f.amp + 0.05 * wake), vivid = f.vivid ?? 0, smoke = f.cloud ?? 0, storm = f.calm ? 0 : (f.storm ?? 0);
    // discharges from the heart along the network: which light is hit, and how bright it still is
    const web = f.web ?? 0;
    const hits: { k: number; v: number }[] = [];
    if (web > 0.01 && !f.calm)
      for (const [slot, len] of [[0, 0.83 - 0.3 * Math.min(1, f.amp + storm * 0.4)], [1, 1.37]]) {
        const j = Math.floor(f.t / len), chance = Math.abs(Math.sin(j * 127.1 + slot * 311.7) * 43758.5453) % 1, age = f.t - j * len;
        const v = Math.exp(-age * 7.5) * (0.85 + 0.15 * Math.cos(age * 60)) * web * Math.min(1, this.born * 1.2);
        if (v > 0.03) hits.push({ k: Math.floor(chance * this.bolts.length), v });
      }
    const cores = new Float32Array(12);
    for (let i = 0; i < 12; i++) {
      const lit = Math.min(1, Math.max(0, this.born * 15 - i - 2)); // they catch fire one by one
      let comet = 0;
      for (let j = 0; j < 2; j++) comet = Math.max(comet, Math.exp(-((((this.lap * 0.5 + j / 2 - i / 12) % 1) + 1) % 1) * 7));
      cores[i] = lit * Math.min(1.35, n.base + (1 - n.base) * comet + 0.5 * f.amp + 0.35 * f.listen + 0.8 * wake + 0.5 * done);
    }
    for (const { k, v } of hits) cores[k] = Math.min(1.7, cores[k] + 1.1 * v);
    const talk = n.talk * Math.min(1, f.amp * 1.5);
    const flick = n.glitch > 0.4 && sway && Math.sin(f.t * 43) > 0.6 ? 0.35 : 1;

    const night = hueMatrix(f.night ?? 0);
    const use = (pr: Program) => {
      gl.useProgram(pr.p);
      gl.uniform3fv(pr.u('uAcc'), acc as unknown as number[]);
      gl.uniform3fv(pr.u('uHot'), hot as unknown as number[]);
      gl.uniformMatrix3fv(pr.u('uTurn'), false, turn);
      gl.uniformMatrix3fv(pr.u('uNight'), false, night);
      gl.uniform1f(pr.u('uT'), f.t);
      gl.uniform1f(pr.u('uZoom'), zoom);
      return pr;
    };
    const main = 1 - 0.17 * n.clones;
    const creature = (pr: Program, place: V3 = [0, 0, main], facing_ = turn) => {
      use(pr);
      gl.uniformMatrix3fv(pr.u('uTurn'), false, facing_);
      gl.uniform3f(pr.u('uPlace'), place[0], place[1], place[2]);
      gl.uniform1fv(pr.u('uCore'), cores);
      gl.uniform1f(pr.u('uLid'), lid);
      gl.uniform1f(pr.u('uGape'), n.jaw + 0.24 * talk + 0.02 * beat);
      gl.uniform1f(pr.u('uTilt'), -0.42 + 0.06 * talk);
      gl.uniform1f(pr.u('uBorn'), this.born);
      gl.uniform1f(pr.u('uSlither'), sway);
      gl.uniform1f(pr.u('uHeart'), n.heart * (0.75 + 0.5 * pulse) * flick);
      gl.uniform1f(pr.u('uRim'), 0.95 + 0.4 * wake);
      gl.uniform1f(pr.u('uVivid'), vivid);
      gl.bindVertexArray(this.vao.dragon);
      gl.drawArrays(gl.TRIANGLES, 0, this.count.dragon);
    };
    const quad = () => {
      gl.bindVertexArray(this.vao.quad);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    };

    // -- small copy of the silhouette and its lights, blurred twice: the glow
    const [t0, t1, t2, t3] = this.targets;
    gl.disable(gl.BLEND);
    gl.enable(gl.DEPTH_TEST);
    gl.depthMask(true);
    gl.bindFramebuffer(gl.FRAMEBUFFER, t0.fb);
    gl.viewport(0, 0, t0.size, t0.size);
    gl.clearColor(0, 0, 0, 0);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    creature(this.programs.mask);
    gl.disable(gl.DEPTH_TEST);
    const blur = (from: Target, to: Target, x: number, y: number) => {
      const pr = this.programs.blur;
      gl.useProgram(pr.p);
      gl.bindFramebuffer(gl.FRAMEBUFFER, to.fb);
      gl.viewport(0, 0, to.size, to.size);
      gl.activeTexture(gl.TEXTURE0);
      gl.bindTexture(gl.TEXTURE_2D, from.tex);
      gl.uniform1i(pr.u('uTex'), 0);
      gl.uniform2f(pr.u('uStep'), x / to.size, y / to.size);
      quad();
    };
    blur(t0, t1, 1, 0);
    blur(t1, t0, 0, 1);
    blur(t0, t2, 1, 0);
    blur(t2, t3, 0, 1);
    blur(t3, t2, 1.6, 0);
    blur(t2, t3, 0, 1.6);

    const glow = (back: boolean) => {
      const pr = use(this.programs.glow);
      gl.activeTexture(gl.TEXTURE0);
      gl.bindTexture(gl.TEXTURE_2D, t0.tex);
      gl.activeTexture(gl.TEXTURE1);
      gl.bindTexture(gl.TEXTURE_2D, t3.tex);
      gl.uniform1i(pr.u('uNear'), 0);
      gl.uniform1i(pr.u('uFar'), 1);
      gl.uniform1f(pr.u('uBack'), back ? 1 : 0);
      gl.uniform1f(pr.u('uAura'), (0.8 + 0.25 * beat + 0.5 * wake + 0.3 * f.amp) * flick * (1 + 0.45 * vivid));
      quad();
    };
    const cloud = (front: boolean) => {
      if (smoke < 0.01) return;
      const pr = use(this.programs.cloud);
      gl.uniform1f(pr.u('uCloud'), smoke * Math.min(1, this.born * 1.6));
      gl.uniform1f(pr.u('uFront'), front ? 1 : 0);
      gl.uniform1f(pr.u('uStorm'), storm);
      gl.uniform1f(pr.u('uSize'), 0.76 * zoom);
      gl.enable(gl.BLEND);
      gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
      quad();
      gl.blendFunc(gl.ONE, gl.ONE);
      gl.disable(gl.BLEND);
    };

    // -- the picture
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.viewport(0, 0, S, S);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    glow(true);
    cloud(false);
    if (n.clones > 0.03) {
      gl.enable(gl.BLEND);
      gl.blendFunc(gl.ONE, gl.ONE);
      for (let i = 0; i < 4; i++) {
        const at = (i + 0.5) * (Math.PI / 2) + 0.10 * Math.sin(f.t * 0.7 + i), out = 0.66 * n.clones;
        const pr = this.programs.ghost;
        gl.useProgram(pr.p);
        gl.uniform1f(pr.u('uGhost'), n.clones * (0.62 + 0.22 * Math.sin(f.t * 2.1 + i * 1.9)));
        creature(pr, [Math.cos(at) * out, Math.sin(at) * out * 0.92, 0.36], qMat(qMul(qAxis(0, 1, 0, f.t * 0.9 + i * 1.6), this.q)));
      }
      gl.disable(gl.BLEND);
    }
    gl.enable(gl.DEPTH_TEST);
    creature(this.programs.dragon);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE);
    gl.depthMask(false);

    if (web > 0.01) {
      const pr = use(this.programs.web);
      gl.uniform1f(pr.u('uWeb'), web);
      gl.uniform1f(pr.u('uFlow'), 0.55 + 0.5 * f.amp + 0.35 * storm);
      gl.uniform1f(pr.u('uBorn'), this.born);
      gl.uniform1f(pr.u('uThick'), 0.008 + 2.6 / S);
      gl.uniform1f(pr.u('uBolt'), 0);
      gl.bindVertexArray(this.vao.web);
      gl.drawArrays(gl.TRIANGLES, 0, this.lines);
      for (const { k, v } of hits) {
        gl.uniform1f(pr.u('uBolt'), v * 1.25);
        gl.drawArrays(gl.TRIANGLES, this.bolts[k][0], this.bolts[k][1]);
      }
    }
    const heart = use(this.programs.heart);
    gl.uniform1f(heart.u('uSize'), 0.40 * main * zoom * (0.9 + 0.25 * pulse) * (1 + 0.75 * n.hell));
    gl.uniform1f(heart.u('uHeart'), n.heart * this.born * flick);
    gl.uniform1f(heart.u('uPulse'), pulse);
    gl.uniform1f(heart.u('uHell'), n.hell);
    gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); // black fire has to cover what is behind it
    quad();
    gl.blendFunc(gl.ONE, gl.ONE);

    const hoop = (m: Float32Array, radius: number, v: number, gaps = 0, wave = 0, waves = 7, warm = 0.4, thick = 1) => {
      if (v < 0.02) return;
      const pr = use(this.programs.hoop);
      gl.uniformMatrix3fv(pr.u('uTurn'), false, m);
      gl.uniform1f(pr.u('uRadius'), radius);
      gl.uniform1f(pr.u('uThick'), (0.0034 + 1.1 / S) * thick);
      gl.uniform1f(pr.u('uWave'), wave);
      gl.uniform1f(pr.u('uWaves'), waves);
      gl.uniform1f(pr.u('uGaps'), gaps);
      gl.uniform1f(pr.u('uV'), v);
      gl.uniform3fv(pr.u('uCol'), mix(acc, hot, warm) as unknown as number[]);
      gl.bindVertexArray(this.vao.hoop);
      gl.drawArrays(gl.TRIANGLE_STRIP, 0, this.count.hoop);
    };
    for (let j = 0; j < 3; j++) {
      const u = (f.t * 0.5 + j / 3) % 1; // your voice, drawn in toward its heart
      hoop(turn, 0.8 - 0.5 * u, n.shells * Math.sin(Math.PI * u) * (0.35 + 0.9 * f.listen) * sway, 0, 0.05 * f.listen, 9);
    }
    hoop(turn, 0.60, n.voice * (0.35 + 0.7 * f.amp), 0, 0.15 * f.amp, 11, 0.7);
    hoop(turn, 0.60, n.voice * (0.2 + 0.5 * f.amp), 0, -0.10 * f.amp, 6, 0.3);
    if (cut < 1.5) { // Full Counter: what came in goes back out, stronger
      const flat = qMat([1, 0, 0, 0]);
      if (cut < 0.16) hoop(flat, 1.7 - cut * 6.4, 0.9, 0, 0.02, 9, 0.2, 1.5);
      hoop(flat, 0.68, Math.exp(-cut * 5) * 1.3, 0, 0, 7, 1, 3.2);
      for (const [late, v] of [[0.1, 1.5], [0.24, 0.9], [0.4, 0.55]])
        if (cut > late) hoop(flat, 0.68 + (cut - late) * 1.7, v * Math.exp(-(cut - late) * 3.1), 0, 0.035, 13, 0.6, 2.6 - late * 3);
    }
    if (f.sinceDone < 1.6) hoop(turn, 0.3 + f.sinceDone * 0.9, done * 0.9);
    if (f.sinceWake < 1.2) hoop(turn, 0.25 + f.sinceWake * 1.2, wake);

    if (!f.calm) {
      const pr = use(this.programs.spark);
      gl.uniform1f(pr.u('uSparks'), n.sparks * this.born);
      gl.uniform1f(pr.u('uPx'), S / 210);
      gl.uniform1f(pr.u('uBurst'), wake + done);
      gl.bindVertexArray(this.vao.spark);
      gl.drawArrays(gl.POINTS, 0, this.count.spark);
    }
    gl.disable(gl.DEPTH_TEST);
    cloud(true);
    gl.enable(gl.BLEND);
    if (storm > 0.01) {
      const pr = use(this.programs.storm);
      gl.uniform1f(pr.u('uStorm'), storm);
      gl.uniform1f(pr.u('uSize'), 0.76 * zoom);
      gl.uniform1f(pr.u('uFine'), 0.011 + 1.6 / S);
      quad();
    }
    glow(false);
    gl.depthMask(true);
    gl.bindVertexArray(null);
  }

  dispose() {
    const gl = this.gl;
    this.dropTargets();
    for (const b of this.buffers) gl.deleteBuffer(b);
    for (const v of Object.values(this.vao)) gl.deleteVertexArray(v);
    for (const p of Object.values(this.programs)) gl.deleteProgram(p.p);
  }
}
