/**
 * A drawn figure that lives: it breathes, its hair and coat move in the wind, an aura burns behind it, and it arrives with a cut.
 * One picture, warped a little in a shader; which parts are loose is said here, in shares of the picture. Our own drawings only.
 */
import { hueMatrix, hueOf } from './look';

export type Drawn = 'wrath' | 'envy' | 'greed' | 'sloth' | 'lust' | 'gluttony' | 'pride';
type Part = readonly [x: number, y: number, rx: number, ry: number, how: number];
export type Figure = { who: string; aspect: number; loose: readonly Part[]; marks?: { eye: readonly [number, number] } }; // marks: always in its battle form

const GREED: readonly Part[] = [[0.88, 0.72, 0.18, 0.17, 1], [0.24, 0.76, 0.13, 0.13, 0.8], [0.2, 0.37, 0.13, 0.1, 0.7], [0.37, 0.19, 0.1, 0.07, 0.3], [0.62, 0.17, 0.12, 0.08, 0.3]];
const ENVY: readonly Part[] = [[0.74, 0.33, 0.1, 0.16, 0.45], [0.9, 0.72, 0.16, 0.17, 1], [0.36, 0.68, 0.09, 0.12, 0.45], [0.66, 0.85, 0.14, 0.07, 0.6]];
const WRATH: readonly Part[] = [[0.72, 0.16, 0.2, 0.1, 1], [0.1, 0.32, 0.15, 0.32, 0.6], [0.9, 0.27, 0.16, 0.3, 0.6], [0.86, 0.68, 0.24, 0.24, 1], [0.13, 0.8, 0.1, 0.15, 0.6]];
const mirrored = (parts: readonly Part[]): Part[] => parts.map(([x, ...rest]) => [1 - x, ...rest] as Part);

// Sloth, Lust, Gluttony and Pride wear the mask of their beast (scripts/dress_figures.py): it stays as still as a face would
export const FIGURES: Record<Drawn, Figure> = {
  wrath: {
    who: 'The Warden of the Ring', aspect: 1340 / 1781, marks: { eye: [0.3915, 0.0925] }, loose: WRATH,
  },
  envy: {
    who: 'The Warden of the Hammer', aspect: 989 / 1880, loose: [...ENVY, [0.33, 0.11, 0.12, 0.07, 0.55]],
  },
  greed: {
    who: 'The Warden of the Staff', aspect: 0.632, loose: [...GREED, [0.5, 0.05, 0.11, 0.045, 0.3]],
  },
  sloth: { who: 'The Sleeping Warden', aspect: 783 / 1240, loose: GREED },
  lust: { who: 'The Horned Warden', aspect: 642 / 1240, loose: ENVY },
  gluttony: { who: 'The Tusked Warden', aspect: 648 / 1240, loose: mirrored(ENVY) },
  pride: { who: 'The Crowned Warden', aspect: 933 / 1240, loose: mirrored(WRATH) },
};

/** What the painter needs of a picture. Our own drawings lie with the page, the user's come from the server of this PC. */
export type Shown = Pick<Figure, 'aspect' | 'loose' | 'marks'> & { src: string; ink?: string };
export const shown = (name: Drawn): Shown => ({ ...FIGURES[name], src: `/scene/figures/${name}.webp`, ink: FIGURES[name].marks && `/scene/figures/${name}-marks.webp` });
/** Nobody knows where hair and coat are in a picture the user brings: only its outer parts move, the more the lower they are. */
export const EDGES: readonly Part[] = [[0.06, 0.74, 0.2, 0.2, 0.75], [0.94, 0.74, 0.2, 0.2, 0.75], [0.05, 0.36, 0.14, 0.2, 0.5], [0.95, 0.36, 0.14, 0.2, 0.5]];

/** Whose drawing a mode shows. A mode of your own borrows the Warden, in its own colour. */
export function figureOf(mode: string): { name: Drawn; borrowed: boolean } {
  return Object.keys(FIGURES).includes(mode) ? { name: mode as Drawn, borrowed: false } : { name: 'wrath', borrowed: true };
}

/** How far the violet light on a borrowed figure is turned towards the colour of the mode. */
export const turnTo = (accent: string): number => {
  const t = hueOf(accent) - 300;
  return t < -180 ? t + 360 : t;
};

/** How strongly the aura burns (0 to 1). */
export function power(mood: string, level: number, battle: boolean): number {
  const p = mood === 'think' || mood === 'work' ? 1 : mood === 'speak' ? 0.62 + level * 0.35 : mood === 'listen' ? 0.55 + level * 0.4 : mood === 'done' ? 0.9 : mood === 'sleep' ? 0.08 : 0.4;
  return Math.min(1, battle ? Math.max(p, 0.58) : p);
}

export const MARGIN = 0.1; // room around the picture for the aura

const VERT = 'attribute vec2 a;varying vec2 v;void main(){v=vec2(a.x*.5+.5,.5-a.y*.5);gl_Position=vec4(a,0.,1.);}';
const FRAG = `precision highp float;varying vec2 v;
uniform sampler2D pic,loose,marks;uniform float t,power,born,turn,ratio,spread;uniform vec2 eye;uniform vec3 acc;uniform mat3 hue;
float h(vec2 p){return fract(sin(dot(p,vec2(41.3,289.1)))*43758.5453);}
float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x),f.y);}
vec4 at(vec2 p){return p.x<0.||p.y<0.||p.x>1.||p.y>1.?vec4(0):texture2D(pic,p);}
void main(){
  vec2 p=(v-${MARGIN.toFixed(2)})/${(1 - 2 * MARGIN).toFixed(2)};
  float b=sin(t*1.25),up=smoothstep(.95,.12,p.y);
  vec2 q=p;
  q.y+=b*.0030*up;q.x=.5+(q.x-.5)*(1.-b*.007*exp(-pow((p.y-.2)*7.,2.)));q.x+=sin(t*.55)*.0035*up*up;
  float w=texture2D(loose,clamp(q,0.,1.)).r;
  float gust=.7+.5*sin(t*.37)+.3*power;
  q+=w*gust*vec2(sin(t*1.9+q.y*8.+q.x*3.)*.0125+sin(t*3.3+q.y*17.)*.0035,cos(t*1.45+q.x*9.)*.0052);
  vec4 c=at(q);
  if(turn>.5){float k=smoothstep(.02*c.a,.22*c.a+.001,min(c.r,c.b)-c.g);c.rgb=mix(c.rgb,clamp(hue*c.rgb,0.,c.a),k);}
  if(spread>0.){ // the darkness climbs further the harder it works, and never quite holds still
    vec2 m=texture2D(marks,q).rg;float reach=smoothstep(.0,.06,m.r-(1.-spread)+.05*sin(t*1.7+p.y*40.)+.03*sin(t*4.1+p.x*70.));
    float in_=smoothstep(.40,.60,m.g)*reach,rim=smoothstep(.12,.40,m.g)*reach*(1.-in_);
    c.rgb=mix(c.rgb,vec3(.018,.0,.03)*c.a,in_*.96);c.rgb+=vec3(.62,.12,1.)*rim*c.a*(.5+.4*power);
    vec2 d=(q-eye)*vec2(ratio,1.);float l=length(d*vec2(1.,1.7));c.rgb+=vec3(.72,.22,1.)*c.a*(exp(-l*l*52000.)*1.1+exp(-l*l*4200.)*.38)*(.55+.6*power);
  }
  float top=max(c.r,max(c.g,c.b)),low=min(c.r,min(c.g,c.b));
  float hot=smoothstep(.9,.985,dot(normalize(c.rgb+.002),normalize(acc+.002)))*smoothstep(.3,.75,top)*(top-low);
  c.rgb+=acc*hot*(.25+.45*power)*(.6+.4*sin(t*2.3+p.y*6.));
  c.rgb*=.93+.14*power*exp(-pow((p.x-.5)*2.4,2.));
  // Fire: how near the figure is (a soft outline), torn by noise that rises
  vec2 r=vec2(p.x*ratio,p.y);
  float big=n(vec2(r.x*8.,r.y*3.+t*1.05)),fine=n(vec2(r.x*21.+big*2.2,r.y*6.5+t*2.2)),tips=n(vec2(r.x*44.+fine,r.y*13.+t*3.7));
  float lick=smoothstep(.22,.88,big*.34+fine*.46+tips*.2);
  float near=texture2D(loose,clamp(v+vec2((big-.5)*.04+(tips-.5)*.012,lick*(.066+.075*power)-.012),0.,1.)).g;
  float a=near*1.25+(fine-.5)*.26+(tips-.5)*.12-(.585-.25*power);
  a-=smoothstep(.74,1.04,p.y)*1.2;
  // Three flat tones with hard edges, as a flame is drawn: dark, bright, and a black heart
  float fa=smoothstep(.0,.045,a),mid=smoothstep(.10,.135,a),core=smoothstep(.25,.29,a);
  vec3 fire=mix(mix(acc*.5,acc*1.08,mid),acc*.05+vec3(.012,.0,.02),core);
  float thick=mix(mix(.62,.88,mid),.93,core);
  vec4 o=c+vec4(fire*thick,thick)*fa*(1.-c.a);
  if(born<1.){
    float line=p.y*.78+p.x*.34,cut=born*1.5-.2,e=exp(-abs(line-cut)*46.);
    o*=smoothstep(cut+.012,cut-.012,line);o+=vec4(mix(acc,vec3(1.),.6),1.)*e*(c.a*.85+.15*step(.0,p.x)*step(p.x,1.))*(1.-born*.6);
  }
  gl_FragColor=o;
}`;

/** Two small soft pictures in one: red says where the figure is loose, green (with the margin around it) how near it is. */
function looseness(parts: readonly Part[], im: HTMLImageElement): HTMLCanvasElement {
  const c = document.createElement('canvas'), W = 96, H = 160;
  c.width = W;
  c.height = H;
  const g = c.getContext('2d')!;
  g.fillStyle = '#000';
  g.fillRect(0, 0, W, H);
  g.globalCompositeOperation = 'lighten';
  for (const [x, y, rx, ry, how] of parts) {
    g.save();
    g.translate(x * W, y * H);
    g.scale(rx * W, ry * H);
    const s = g.createRadialGradient(0, 0, 0, 0, 0, 1), on = Math.round(how * 255);
    s.addColorStop(0, `rgb(${on},0,0)`);
    s.addColorStop(0.45, `rgb(${Math.round(on * 0.72)},0,0)`);
    s.addColorStop(1, 'rgb(0,0,0)');
    g.fillStyle = s;
    g.fillRect(-1, -1, 2, 2);
    g.restore();
  }
  const s = document.createElement('canvas'), o = s.getContext('2d')!;
  s.width = W;
  s.height = H;
  for (const [blur, strength] of [[7, 0.55], [3, 0.5]]) {
    o.filter = `blur(${blur}px) brightness(0) invert(1)`;
    o.globalAlpha = strength;
    o.drawImage(im, W * MARGIN, H * MARGIN, W * (1 - 2 * MARGIN), H * (1 - 2 * MARGIN));
  }
  const all = g.getImageData(0, 0, W, H), soft = o.getImageData(0, 0, W, H).data;
  for (let i = 0; i < soft.length; i += 4) all.data[i + 1] = soft[i + 3];
  g.putImageData(all, 0, 0);
  return c;
}

export type Painter = { draw: (o: { t: number; power: number; born: number; accent: string }) => void; size: (w: number, h: number) => void; end: () => void };

/** Gives back null where WebGL is not to be had; the page then shows the plain picture. */
export async function painter(canvas: HTMLCanvasElement, f: Shown, turn: number): Promise<Painter | null> {
  const gl = canvas.getContext('webgl', { alpha: true, premultipliedAlpha: true, antialias: false, powerPreference: 'low-power' });
  if (!gl) return null;
  const im = new Image();
  im.src = f.src;
  await im.decode();
  const make = (type: number, source: string): WebGLShader => {
    const s = gl.createShader(type)!;
    gl.shaderSource(s, source);
    gl.compileShader(s);
    return s;
  };
  const p = gl.createProgram()!;
  gl.attachShader(p, make(gl.VERTEX_SHADER, VERT));
  gl.attachShader(p, make(gl.FRAGMENT_SHADER, FRAG));
  gl.linkProgram(p);
  if (!gl.getProgramParameter(p, gl.LINK_STATUS)) return null;
  gl.useProgram(p);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0);
  gl.bindAttribLocation(p, 0, 'a');
  gl.vertexAttribPointer(gl.getAttribLocation(p, 'a'), 2, gl.FLOAT, false, 0, 0);
  let ink: HTMLImageElement | null = null;
  if (f.ink) {
    ink = new Image();
    ink.src = f.ink;
    await ink.decode();
  }
  const texture = (unit: number, source: TexImageSource, premultiply: boolean): void => {
    gl.activeTexture(gl.TEXTURE0 + unit);
    gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, premultiply);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, source);
    for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
  };
  texture(0, im, true);
  texture(1, looseness(f.loose, im), false);
  if (ink) texture(2, ink, false);
  const u = (id: string) => gl.getUniformLocation(p, id);
  const at = { t: u('t'), power: u('power'), born: u('born'), acc: u('acc'), spread: u('spread') };
  gl.uniform1i(u('pic'), 0);
  gl.uniform1i(u('loose'), 1);
  gl.uniform1i(u('marks'), 2);
  gl.uniform2f(u('eye'), ...(f.marks?.eye ?? [0, 0]) as [number, number]);
  gl.uniform1f(u('turn'), turn ? 1 : 0);
  gl.uniform1f(u('ratio'), f.aspect);
  gl.uniformMatrix3fv(u('hue'), false, hueMatrix(turn));
  return {
    draw: ({ t, power: burn, born, accent }) => {
      gl.uniform1f(at.t, t);
      gl.uniform1f(at.power, burn);
      gl.uniform1f(at.born, born);
      gl.uniform1f(at.spread, f.marks ? 0.6 + 0.4 * burn : 0);
      gl.uniform3f(at.acc, ...([1, 3, 5].map((i) => parseInt(accent.slice(i, i + 2), 16) / 255) as [number, number, number]));
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    },
    size: (w, h) => {
      canvas.width = w;
      canvas.height = h;
      gl.viewport(0, 0, w, h);
    },
    end: () => gl.getExtension('WEBGL_lose_context')?.loseContext(),
  };
}
