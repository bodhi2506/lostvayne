/**
 * The seven modes. The seals at the top choose one, the settings change what a mode looks and sounds like.
 * They live in src/ultron/modes.py, so the voice, the page and the floating dragon always agree.
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import sins from '../../../../src/ultron/orb_frames/sins.json';
import { authHeaders } from '../../lib/api';

export type Mode = {
  name: string; beast: string; title: string; about: string; accent: string; changed: boolean;
  length: 'short' | 'normal' | 'detailed'; manner: string;
};
type All = { current: string; modes: Mode[] };
type Change = Partial<Pick<Mode, 'accent' | 'length' | 'manner'>>;

const shapeOf = (beast: string): string => {
  const s = sins.find((x) => x.beast === beast), line = (p: number[][]) => `M${p.map((q) => q.join(' ')).join('L')}Z`;
  return s ? [s.shape, ...s.holes].map(line).join('') : '';
};
export const Beast = ({ beast }: { beast: string }) => (
  <svg viewBox="-56 -56 112 112" aria-hidden="true"><path fillRule="evenodd" d={shapeOf(beast)} /></svg>
);
export const sinOf = (name: string): string => name.charAt(0).toUpperCase() + name.slice(1);

/** `news`: the mode the server reports every two seconds, so a mode chosen by voice shows here as well. */
export function useModes(onChange: (m: Mode) => void) {
  const [all, setAll] = useState<All>({ current: '', modes: [] });
  const known = useRef('');
  const changed = useRef(onChange);
  changed.current = onChange;

  const take = useCallback((d: All) => {
    const was = known.current;
    known.current = d.current;
    setAll(d);
    const now = d.modes.find((m) => m.name === d.current);
    if (now && was && was !== d.current) changed.current(now);
  }, []);
  const load = useCallback(() => {
    void fetch('/v1/ultron/modes', { headers: authHeaders() }).then((r) => (r.ok ? r.json() : null)).then((d) => d && take(d)).catch(() => undefined);
  }, [take]);
  const send = useCallback(
    (body: { current?: string; name?: string; change?: Change; reset?: boolean }) => {
      void fetch('/v1/ultron/modes', { method: 'POST', headers: authHeaders({ 'Content-Type': 'application/json' }), body: JSON.stringify(body) })
        .then((r) => (r.ok ? r.json() : null)).then((d) => d && take(d)).catch(() => undefined);
    },
    [take],
  );
  const news = useCallback((name?: string) => { if (name && name !== known.current) load(); }, [load]);
  useEffect(load, [load]);
  return { modes: all.modes, mode: all.modes.find((m) => m.name === all.current), send, news };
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
          style={{ '--sin': m.accent } as React.CSSProperties} onClick={() => choose(m.name)} aria-label={`${sinOf(m.name)}: ${m.title}. ${m.about}`}
        >
          <Beast beast={m.beast} />
          <span className="lv-tip" aria-hidden="true"><b>{sinOf(m.name)}</b>{m.title}<i>{m.about}</i></span>
        </button>
      ))}
    </div>
  );
}

/** The part of the settings in which a mode is chosen and changed. */
export function ModeEditor({ modes, mode, send }: { modes: Mode[]; mode?: Mode; send: ReturnType<typeof useModes>['send'] }) {
  const [manner, setManner] = useState('');
  useEffect(() => setManner(mode?.manner ?? ''), [mode?.name, mode?.manner]);
  if (!mode) return null;
  const change = (c: Change) => send({ name: mode.name, change: c });
  return (
    <fieldset className="lv-modes">
      <legend>Mode</legend>
      <div className="lv-mode-list">
        {modes.map((m) => (
          <button key={m.name} type="button" aria-pressed={m.name === mode.name} style={{ '--sin': m.accent } as React.CSSProperties} onClick={() => send({ current: m.name })}>
            <Beast beast={m.beast} />
            <span><b>{sinOf(m.name)}</b><small>{m.about}</small></span>
          </button>
        ))}
      </div>
      <p className="lv-mode-now">Change {sinOf(mode.name)}, {mode.title}</p>
      <label className="lv-row">
        Colour
        <input type="color" value={mode.accent} onChange={(e) => change({ accent: e.target.value })} />
      </label>
      <label>
        Length of answers
        <select value={mode.length} onChange={(e) => change({ length: e.target.value as Mode['length'] })}>
          <option value="short">Short: one or two sentences</option>
          <option value="normal">Normal: up to four sentences</option>
          <option value="detailed">Detailed: with reasons and an example</option>
        </select>
      </label>
      <label>
        How it talks, in your own words
        <textarea rows={4} maxLength={300} value={manner} onChange={(e) => setManner(e.target.value)} onBlur={() => manner.trim() && manner !== mode.manner && change({ manner })} />
      </label>
      {mode.changed && <button type="button" className="jv-reset" onClick={() => send({ name: mode.name, reset: true })}>Give {sinOf(mode.name)} its own look back</button>}
    </fieldset>
  );
}
