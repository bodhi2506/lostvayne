/**
 * The world behind the page, set like the panels of a comic: a painted night, the figure of the sin that is on,
 * panels that cut across, and lettering that slides behind the dragon. Pictures only, so it is hidden from readers.
 */
import { memo, useEffect, useState } from 'react';
import { figureOf } from '../../lib/figure';
import { type Look, turnViolet, wordsOf } from '../../lib/look';
import { Figure } from './Figure';
import { type Mode, nameOf, Seal } from './Modes';
import { OwnImage } from './Own';

const painted = new Map<string, Promise<string>>();

/** The violet of a painting turned to another colour, once. A CSS filter would do it again for every picture on the screen, and turn the skin as well. */
function paint(src: string, turn: number): Promise<string> {
  const key = `${src} ${turn}`, before = painted.get(key);
  if (before) return before;
  const now = (async () => {
    const im = new Image();
    im.src = src;
    await im.decode();
    const c = document.createElement('canvas'), g = c.getContext('2d', { willReadFrequently: true });
    c.width = im.naturalWidth;
    c.height = im.naturalHeight;
    if (!g) return src;
    g.drawImage(im, 0, 0);
    const all = g.getImageData(0, 0, c.width, c.height);
    turnViolet(all.data, turn);
    g.putImageData(all, 0, 0);
    const blob = await new Promise<Blob | null>((r) => c.toBlob(r, 'image/webp', 0.92));
    return blob ? URL.createObjectURL(blob) : src;
  })().catch(() => src);
  painted.set(key, now);
  return now;
}

function Painting({ src, turn, className }: { src: string; turn: number; className?: string }) {
  const [url, setUrl] = useState(turn ? '' : src);
  useEffect(() => {
    let here = true;
    if (!turn) setUrl(src);
    else void paint(src, turn).then((u) => here && setUrl(u));
    return () => { here = false; };
  }, [src, turn]);
  return url ? <img src={url} alt="" className={className} /> : null;
}

/** One line of lettering, twice in a row, so that it can slide on without an end. */
function Slide({ words, from, slow }: { words: string[]; from: number; slow?: boolean }) {
  const line = [...words.slice(from), ...words.slice(0, from)];
  return (
    <p className={slow ? 'slow' : ''}>
      {[0, 1].map((copy) => line.map((w, i) => <span key={`${copy} ${i}`} className={i % 2 ? 'full' : ''}>{w}</span>))}
    </p>
  );
}

export const Stage = memo(function Stage({ look, turn, mode, mine, accent, battle, live }: { look: Look; turn: number } & Parameters<typeof Figure>[0]) {
  const words = wordsOf(look.words);
  return (
    <div className="lv-scene" aria-hidden="true">
      {look.world !== 'plain' && <Painting src="/scene/sky.webp" turn={turn} className="lv-night" />}
      {look.letters && <div className="lv-type"><Slide words={words} from={0} /><Slide words={words} from={2} slow /><Slide words={words} from={1} /><Slide words={words} from={3} slow /></div>}
      {look.world === 'kingdom' && <Painting src="/scene/ruins.webp" turn={turn} />}
      {look.world === 'kingdom' && <Painting src="/scene/ground.webp" turn={turn} />}
      {look.hero !== 'none' && (
        <Figure mode={mode} mine={mine} accent={accent} turn={turn} battle={battle} live={live} />
      )}
      <div className="lv-shade" />
    </div>
  );
});

export type Cut = { kind: 'eyes' | 'strike'; key: number } | { kind: 'mode'; key: number; mode: Mode } | null;

/** A panel that cuts across the page: the eyes when it wakes, the blow when you interrupt it, the seal of a new mode. */
export function CutIn({ cut }: { cut: Cut }) {
  if (!cut) return null;
  const word = cut.kind === 'strike' ? 'Full Counter' : cut.kind === 'mode' ? nameOf(cut.mode) : '';
  return (
    <div key={cut.key} className={`lv-cut lv-cut-${cut.kind}`} aria-hidden="true">
      {cut.kind === 'mode' && cut.mode.mine?.figure
        ? <OwnImage mode={cut.mode.name} part="eyes" v={cut.mode.mine.figure.v} />
        : <img src={cut.kind === 'mode' ? `/scene/figures/${figureOf(cut.mode.name).name}-eyes.webp` : `/scene/${cut.kind}.webp`} alt="" />}
      {cut.kind === 'mode' && <Seal m={cut.mode} />}
      {word && <b>{word}{cut.kind === 'mode' && <small>{cut.mode.title}</small>}</b>}
    </div>
  );
}
