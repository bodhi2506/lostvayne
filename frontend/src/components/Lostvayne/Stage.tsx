/**
 * The world behind the page, set like the panels of a comic: a painted night, the Warden of the Ring as the big figure,
 * ink sketches in slanted panels, and lettering that slides behind the dragon. Pictures only, so it is hidden from readers.
 */
import { Beast, type Mode, sinOf } from './Modes';

const WORDS = ['WRATH', 'LOSTVAYNE', 'FULL COUNTER', 'DRAGON'];

/** One line of lettering, twice in a row, so that it can slide on without an end. */
function Slide({ from, slow }: { from: number; slow?: boolean }) {
  const line = [...WORDS.slice(from), ...WORDS.slice(0, from)];
  return (
    <p className={slow ? 'slow' : ''}>
      {[0, 1].map((copy) => line.map((w, i) => <span key={`${copy}${w}`} className={i % 2 ? 'full' : ''}>{w}</span>))}
    </p>
  );
}

export function Stage() {
  return (
    <div className="lv-scene" aria-hidden="true">
      <img src="/scene/sky.webp" alt="" className="lv-night" />
      <div className="lv-type"><Slide from={0} /><Slide from={2} slow /><Slide from={1} /><Slide from={3} slow /></div>
      <img src="/scene/ruins.webp" alt="" />
      <img src="/scene/ground.webp" alt="" />
      <div className="lv-warden">
        <img src="/scene/warden.webp" alt="" className="lv-calm" />
        <img src="/scene/unleashed.webp" alt="" className="lv-unleashed" />
        <i className="lv-charge" />
        <i className="lv-charge" />
      </div>
      <div className="lv-shade" />
    </div>
  );
}

/** The ink sketch beside the first words. */
export function Sketch() {
  return (
    <figure className="lv-panel" aria-hidden="true">
      <img src="/scene/strike.webp" alt="" />
      <figcaption>The Warden of the Ring</figcaption>
    </figure>
  );
}

export type Cut = { kind: 'eyes' | 'strike'; key: number } | { kind: 'mode'; key: number; mode: Mode } | null;

/** A panel that cuts across the page: the eyes when it wakes, the blow when you interrupt it, the seal of a new mode. */
export function CutIn({ cut }: { cut: Cut }) {
  if (!cut) return null;
  const word = cut.kind === 'strike' ? 'Full Counter' : cut.kind === 'mode' ? sinOf(cut.mode.name) : '';
  return (
    <div key={cut.key} className={`lv-cut lv-cut-${cut.kind}`} aria-hidden="true">
      <img src={`/scene/${cut.kind === 'strike' ? 'strike' : 'eyes'}.webp`} alt="" />
      {cut.kind === 'mode' && <Beast beast={cut.mode.beast} />}
      {word && <b>{word}{cut.kind === 'mode' && <small>{cut.mode.title}</small>}</b>}
    </div>
  );
}
