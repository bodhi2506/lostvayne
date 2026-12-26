/**
 * The seven modes. The seals at the top choose one, the settings change what a mode looks and sounds like.
 * They live in src/ultron/modes.py, so the voice, the page and the floating dragon always agree.
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import sins from '../../../../src/ultron/orb_frames/sins.json';
import { authHeaders } from '../../lib/api';
import type { Mine } from '../../lib/ownPictures';
import { OwnImage, OwnPictures } from './Own';

export type Mode = {
  name: string; beast: string; title: string; about: string; accent: string; changed: boolean;
  length: 'short' | 'normal' | 'detailed'; manner: string;
  label?: string; // only the mode the user made has a name of its own
  mine?: Mine; // pictures the user chose, on this PC only
};
type All = { current: string; modes: Mode[]; pictures?: Record<string, Mine> };
type Change = Partial<Pick<Mode, 'accent' | 'length' | 'manner' | 'label' | 'beast'>>;

const shapeOf = (beast: string): string => {
  const s = sins.find((x) => x.beast === beast), line = (p: number[][]) => `M${p.map((q) => q.join(' ')).join('L')}Z`;
  return s ? [s.shape, ...s.holes].map(line).join('') : '';
};
export const Beast = ({ beast }: { beast: string }) => (
  <svg viewBox="-56 -56 112 112" aria-hidden="true"><path fillRule="evenodd" d={shapeOf(beast)} /></svg>
);
/** The seal of a mode: the user's own mark, or the beast of the sin. */
export const Seal = ({ m }: { m: Mode }) => (m.mine?.mark ? <OwnImage className="lv-mark" mode={m.name} part="mark" v={m.mine.mark.v} /> : <Beast beast={m.beast} />);
const upper = (name: string): string => name.charAt(0).toUpperCase() + name.slice(1);
export const nameOf = (m: Mode): string => m.label ?? upper(m.name);
/** The line under the logo. */
export const sinOf = (m?: Mode): string => (!m ? 'Dragon’s Sin of Wrath' : m.label ? `${m.label} mode, made by you` : `${upper(m.beast)}’s Sin of ${upper(m.name)}`);

/** `news`: the mode the server reports every two seconds, so a mode chosen by voice shows here as well. */
export function useModes(onChange: (m: Mode) => void) {
  const [all, setAll] = useState<All>({ current: '', modes: [] });
  const known = useRef('');
  const changed = useRef(onChange);
  changed.current = onChange;

  const take = useCallback((all: All) => {
    const d = { ...all, modes: all.modes.map((m) => ({ ...m, mine: all.pictures?.[m.name] })) }, was = known.current;
    known.current = d.current;
    setAll(d);
    const now = d.modes.find((m) => m.name === d.current);
    if (now && was && was !== d.current) changed.current(now);
  }, []);
  const load = useCallback(() => {
    void fetch('/v1/ultron/modes', { headers: authHeaders() }).then((r) => (r.ok ? r.json() : null)).then((d) => d && take(d)).catch(() => undefined);
  }, [take]);
  const send = useCallback(
    /** Gives back what was wrong, or ''. */
    async (body: { current?: string; name?: string; change?: Change; reset?: boolean }): Promise<string> => {
      try {
        const r = await fetch('/v1/ultron/modes', { method: 'POST', headers: authHeaders({ 'Content-Type': 'application/json' }), body: JSON.stringify(body) });
        const d = await r.json();
        if (r.ok) take(d);
        return r.ok ? '' : typeof d.detail === 'string' ? d.detail : 'That did not work.';
      } catch {
        return 'Lostvayne did not answer. Please try again.';
      }
    },
    [take],
  );
  const news = useCallback((name?: string) => { if (name && name !== known.current) load(); }, [load]);
  useEffect(load, [load]);
  return { modes: all.modes, mode: all.modes.find((m) => m.name === all.current), send, news, take: take as (all: unknown) => void };
}

/** The seven seals at the top of the page. */
export function SealPicker({ modes, mode, choose }: { modes: Mode[]; mode?: Mode; choose: (name: string) => void }) {
  if (!modes.length) return null;
  const move = (e: React.KeyboardEvent) => {
    const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
    if (!step) return;
    e.preventDefault();
    e.stopPropagation();
    const at = modes.findIndex((m) => m.name === mode?.name), next = modes[(at + step + modes.length) % modes.length];
    choose(next.name);
    (e.currentTarget.children[modes.indexOf(next)] as HTMLElement).focus();
  };
  return (
    <div className="lv-seals" role="radiogroup" aria-label="Mode" onKeyDown={move}>
      {modes.map((m) => (
        <button
          key={m.name} type="button" role="radio" aria-checked={m.name === mode?.name} tabIndex={m.name === mode?.name ? 0 : -1}
          style={{ '--sin': m.accent } as React.CSSProperties} onClick={() => choose(m.name)} aria-label={`${nameOf(m)}: ${m.title}. ${m.about}`}
        >
          <Seal m={m} />
          <span className="lv-tip" aria-hidden="true"><b>{nameOf(m)}</b>{m.title}<i>{m.about}</i></span>
        </button>
      ))}
    </div>
  );
}

/** The name and the seal of the mode the user makes. */
function NameAndSeal({ name, beast, done }: { name: string; beast: string; done: (c: Change) => Promise<string> }) {
  const [text, setText] = useState(name), [seal, setSeal] = useState(beast), [wrong, setWrong] = useState('');
  const isNew = !name, save = async (c: Change) => setWrong(await done(c));
  return (
    <div className="lv-own">
      <label>
        Its name
        <input value={text} maxLength={18} placeholder="For example Captain" aria-invalid={!!wrong} onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); void save({ label: text, beast: seal }); } }}
          onBlur={() => { if (!isNew && text.trim() && text !== name) void save({ label: text }); }} />
      </label>
      <div className="lv-beasts" role="group" aria-label="Its seal">
        {sins.map((s) => (
          <button key={s.beast} type="button" aria-pressed={s.beast === seal} aria-label={upper(s.beast)} title={upper(s.beast)}
            onClick={() => { setSeal(s.beast); if (!isNew) void save({ beast: s.beast }); }}><Beast beast={s.beast} /></button>
        ))}
      </div>
      {wrong && <p role="alert">{wrong}</p>}
      {isNew && <button type="button" className="jv-reset lv-go" onClick={() => void save({ label: text, beast: seal })}>Make this mode</button>}
    </div>
  );
}

function OwnMode({ send }: { send: ReturnType<typeof useModes>['send'] }) {
  const [open, setOpen] = useState(false);
  if (!open) return <button type="button" className="jv-reset lv-new" onClick={() => setOpen(true)}>Make your own mode</button>;
  return <NameAndSeal name="" beast="dragon" done={(c) => send({ name: 'own', change: c, current: 'own' })} />;
}

function Remove({ name, go }: { name: string; go: () => void }) {
  const [sure, setSure] = useState(false);
  return <button type="button" className="jv-reset" onBlur={() => setSure(false)} onClick={() => (sure ? go() : setSure(true))}>{sure ? `Yes, remove ${name}` : `Remove ${name}`}</button>;
}

/** The part of the settings in which a mode is chosen and changed. */
export function ModeEditor({ modes, mode, send, take }: { modes: Mode[]; mode?: Mode } & Pick<ReturnType<typeof useModes>, 'send' | 'take'>) {
  const [manner, setManner] = useState('');
  useEffect(() => setManner(mode?.manner ?? ''), [mode?.name, mode?.manner]);
  if (!mode) return null;
  const change = (c: Change) => send({ name: mode.name, change: c }), own = mode.name === 'own';
  return (
    <fieldset className="lv-modes">
      <legend>Mode</legend>
      <div className="lv-mode-list">
        {modes.map((m) => (
          <button key={m.name} type="button" aria-pressed={m.name === mode.name} style={{ '--sin': m.accent } as React.CSSProperties} onClick={() => void send({ current: m.name })}>
            <Seal m={m} />
            <span><b>{nameOf(m)}</b><small>{m.about}</small></span>
          </button>
        ))}
      </div>
      {!modes.some((m) => m.name === 'own') && <OwnMode send={send} />}
      <p className="lv-mode-now">Change {nameOf(mode)}{own ? '' : `, ${mode.title}`}</p>
      {own && <NameAndSeal key={mode.label} name={mode.label ?? ''} beast={mode.beast} done={(c) => send({ name: 'own', change: c })} />}
      <label className="lv-row">
        Colour
        <input type="color" value={mode.accent} onChange={(e) => void change({ accent: e.target.value })} />
      </label>
      <label>
        Length of answers
        <select value={mode.length} onChange={(e) => void change({ length: e.target.value as Mode['length'] })}>
          <option value="short">Short: one or two sentences</option>
          <option value="normal">Normal: up to four sentences</option>
          <option value="detailed">Detailed: with reasons and an example</option>
        </select>
      </label>
      <label>
        How it talks, in your own words
        <textarea rows={4} maxLength={300} value={manner} onChange={(e) => setManner(e.target.value)} onBlur={() => manner.trim() && manner !== mode.manner && void change({ manner })} />
      </label>
      <OwnPictures mode={mode.name} name={nameOf(mode)} mine={mode.mine} done={take} />
      {mode.changed && <button type="button" className="jv-reset" onClick={() => void send({ name: mode.name, reset: true })}>Give {nameOf(mode)} its own look back</button>}
      {own && <Remove name={nameOf(mode)} go={() => void send({ name: 'own', reset: true })} />}
    </fieldset>
  );
}
