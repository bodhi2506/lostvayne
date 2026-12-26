/** The figure of the sin that is on: upright at the edge of the stage, and alive (see lib/figure.ts). */
import { useEffect, useRef, useState, type RefObject } from 'react';
import { EDGES, FIGURES, figureOf, MARGIN, painter, power, shown, turnTo } from '../../lib/figure';
import { type Mine, ownPicture } from '../../lib/ownPictures';
import { OwnImage } from './Own';

type Live = { mood: string; level: number };

export function Figure({ mode, mine, accent, turn, battle, live }: { mode: string; mine?: Mine['figure']; accent: string; turn: number; battle: boolean; live: RefObject<() => Live> }) {
  const { name, borrowed } = figureOf(mode), v = mine?.v ?? 0, aspect = mine?.aspect ?? FIGURES[name].aspect, canvas = useRef<HTMLCanvasElement>(null), now = useRef({ accent, battle });
  const [plain, setPlain] = useState(false);
  now.current = { accent, battle };
  const hue = v ? 0 : borrowed ? Math.round(turnTo(accent) / 10) * 10 : name === 'wrath' ? turn : 0;

  useEffect(() => {
    const el = canvas.current!, still = matchMedia('(prefers-reduced-motion: reduce)');
    let raf = 0, over = false, drawn = 0, burn = 0.3, born = still.matches ? 1 : 0, last = performance.now(), end = (): void => undefined;
    const what = v ? ownPicture(mode, 'figure', v).then((src) => ({ src, aspect, loose: EDGES })) : Promise.resolve(shown(name));
    void what.then((f) => painter(el, f, hue)).catch(() => null).then((p) => {
      if (over) return p?.end();
      if (!p) return setPlain(true);
      const fit = (): void => {
        const k = Math.min(1.25, devicePixelRatio || 1), w = Math.round(el.clientWidth * k), h = Math.round(el.clientHeight * k);
        if (w && h && (w !== el.width || h !== el.height)) p.size(w, h);
      };
      const watch = new ResizeObserver(fit);
      watch.observe(el);
      fit();
      const frame = (t: number): void => {
        raf = requestAnimationFrame(frame);
        if (t - drawn < (still.matches ? 900 : born < 1 ? 15 : 31)) return; // 30 pictures a second are enough for wind
        const dt = Math.min(0.1, (t - last) / 1000), l = live.current();
        last = drawn = t;
        burn += (power(l.mood, l.level, now.current.battle) - burn) * (1 - Math.exp(-dt / 0.28));
        born = Math.min(1, born + dt / 0.85);
        p.draw({ t: still.matches ? 1 : t / 1000, power: burn, born, accent: now.current.accent });
      };
      raf = requestAnimationFrame(frame);
      end = () => { cancelAnimationFrame(raf); watch.disconnect(); p.end(); };
    });
    return () => { over = true; end(); };
  }, [name, hue, live, mode, v, aspect]);

  const style = { aspectRatio: aspect, '--room': `${-(MARGIN / (1 - 2 * MARGIN)) * 100}%` } as React.CSSProperties;
  return (
    <div className={`lv-figure lv-figure-${v ? 'mine' : name}`} style={style}>
      {!plain ? <canvas key={`${name} ${hue} ${mode} ${v}`} ref={canvas} /> : v ? <OwnImage mode={mode} part="figure" v={v} /> : <img src={`/scene/figures/${name}.webp`} alt="" />}
    </div>
  );
}

/** A page from the manga beside the first words: the eyes, the figure and its weapon, printed in the colour of the mode. */
export function Panels({ mode, title, mine }: { mode: string; title?: string; mine?: Mine['figure'] }) {
  const { name } = figureOf(mode);
  return (
    <figure key={mode} className="lv-page" aria-hidden="true">
      {(['eyes', 'bust', 'blade'] as const).map((part) => <span key={part} className={part}>{mine ? <OwnImage mode={mode} part={part} v={mine.v} /> : <img src={`/scene/figures/${name}-${part}.webp`} alt="" />}</span>)}
      <figcaption>{mine && title ? title : FIGURES[name].who}</figcaption>
    </figure>
  );
}
