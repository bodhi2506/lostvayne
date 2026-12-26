/** Your own pictures for a mode: choosing them, and showing the mark as a seal and as a medallion that turns in the centre. */
import { useEffect, useRef, useState } from 'react';
import { authHeaders } from '../../lib/api';
import { type Kind, KINDS, type Mine, ownPicture, type Part, unfit } from '../../lib/ownPictures';

/** One of the user's pictures as an ordinary image. */
export function OwnImage({ mode, part, v, className }: { mode: string; part: Part; v: number; className?: string }) {
  const [src, setSrc] = useState('');
  useEffect(() => {
    let here = true;
    ownPicture(mode, part, v).then((u) => here && setSrc(u)).catch(() => undefined);
    return () => { here = false; };
  }, [mode, part, v]);
  return src ? <img src={src} alt="" className={className} draggable={false} /> : null;
}

const LAYERS = [-4, -3, -2, -1, 0, 1, 2, 3, 4];
/** The mark as a thick medallion in the middle of the ring. Nine thin sheets one behind the other look like one solid thing. */
export function Medallion({ mode, v }: { mode: string; v: number }) {
  return (
    <span className="lv-medal" aria-hidden="true">
      <span>{LAYERS.map((z) => <span key={z} className={Math.abs(z) === 4 ? 'face' : ''} style={{ '--z': `${z * 1.6}px` } as React.CSSProperties}><OwnImage mode={mode} part="mark" v={v} /></span>)}</span>
    </span>
  );
}

function Choose({ mode, kind, v, title, about, done }: { mode: string; kind: Kind; v?: number; title: string; about: string; done: (all: unknown) => void }) {
  const [said, setSaid] = useState(''), [busy, setBusy] = useState(false), file = useRef<HTMLInputElement>(null);
  const ask = async (init: RequestInit, after: string, url = `/v1/ultron/pictures/${mode}/${kind}`) => {
    setBusy(true);
    setSaid(init.method === 'POST' ? 'Cutting…' : '');
    try {
      const r = await fetch(url, init), d = await r.json().catch(() => ({}));
      if (r.ok) done(d);
      setSaid(r.ok ? after : typeof d.detail === 'string' ? d.detail : 'That did not work.');
    } catch {
      setSaid('Lostvayne did not answer. Please try again.');
    }
    setBusy(false);
  };
  const take = (f?: File) => {
    if (!f) return;
    const wrong = unfit(f);
    if (wrong) setSaid(wrong);
    else void ask({ method: 'POST', headers: authHeaders({ 'Content-Type': f.type }), body: f }, 'There it is.');
  };
  /** A tap on the eyes: where that is in the picture itself, which stands in the middle of its frame. */
  const eyes = (e: React.MouseEvent) => {
    const im = e.currentTarget.querySelector('img');
    if (!im || !e.detail) return; // pressed with a key: there is no place to go by
    const b = im.getBoundingClientRect(), k = Math.min(b.width / im.naturalWidth, b.height / im.naturalHeight);
    const x = (e.clientX - b.left - b.width / 2) / (im.naturalWidth * k) + 0.5, y = (e.clientY - b.top - b.height / 2) / (im.naturalHeight * k) + 0.5;
    if (x < 0 || x > 1 || y < 0 || y > 1) return;
    void ask({ method: 'POST', headers: authHeaders({ 'Content-Type': 'application/json' }), body: JSON.stringify({ x, y }) }, 'The panels are cut again.', `/v1/ultron/picture-eyes/${mode}`);
  };
  const picture = v ? <OwnImage mode={mode} part={kind} v={v} /> : <i />;
  return (
    <div className="lv-pick">
      {v && kind === 'figure'
        ? <button type="button" className="seen" disabled={busy} aria-label="Tap the eyes to cut the panels again" title="Tap the eyes" onClick={eyes}>{picture}</button>
        : <span className="seen">{picture}</span>}
      <div>
        <b>{title}</b>
        <small>{v && kind === 'figure' ? 'If a panel misses the face, tap the eyes in the small picture' : about}</small>
        <input ref={file} type="file" accept={KINDS.join(',')} hidden onChange={(e) => { take(e.target.files?.[0]); e.target.value = ''; }} />
        <button type="button" className="jv-reset" disabled={busy} aria-label={`Choose a picture: ${title}`} onClick={() => file.current?.click()}>{v ? 'Another picture' : 'Choose a picture'}</button>
        {v ? <button type="button" className="jv-reset" disabled={busy} aria-label={`Take it away: ${title}`} onClick={() => void ask({ method: 'DELETE', headers: authHeaders() }, 'Taken away.')}>Take it away</button> : null}
        <p role="status">{said}</p>
      </div>
    </div>
  );
}

export function OwnPictures({ mode, name, mine, done }: { mode: string; name: string; mine?: Mine; done: (all: unknown) => void }) {
  return (
    <div className="lv-pictures">
      <p className="lv-mode-now">Your own pictures for {name}</p>
      <p>They stay on this PC, outside the project, and are never published. Lostvayne cuts them out, lets them move and prints the manga panels from them.</p>
      <Choose key={`${mode} figure`} mode={mode} kind="figure" v={mine?.figure?.v} title="Figure" about="Best standing, from head to foot, on a plain or transparent background" done={done} />
      <Choose key={`${mode} mark`} mode={mode} kind="mark" v={mine?.mark?.v} title="Mark" about="Turns in the middle of the ring and becomes the seal of this mode" done={done} />
    </div>
  );
}
