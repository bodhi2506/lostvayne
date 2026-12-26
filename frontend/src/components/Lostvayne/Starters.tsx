/** What to say first: worked out on this PC from the talks before (src/ultron/suggest.py). */
import { useEffect, useState } from 'react';
import { authHeaders } from '../../lib/api';

type Item = { text: string; why: string };
const OURS: Item[] = ['What is using my memory?', 'What are my reminders?', 'What can you do for me?', 'Search GitHub for UI animation skills'].map((text) => ({ text, why: '' }));

export function Starters({ say, link }: { say: (text: string) => void; link: string }) {
  const [items, setItems] = useState<Item[]>();
  useEffect(() => {
    let here = true;
    const ask = () => void fetch('/v1/ultron/suggestions', { headers: authHeaders() }).then((r) => (r.ok ? r.json() : null))
      .then((d) => here && setItems(d?.items?.length ? d.items : OURS)).catch(() => here && setItems((was) => was ?? OURS));
    ask();
    const id = setInterval(ask, 300_000); // the time of day counts as well
    return () => { here = false; clearInterval(id); };
  }, [link]);
  const mine = items?.some((i) => i.why);
  return (
    <>
      <p>{mine ? 'Speak, type below, or go on from last time.' : 'Speak, type below, or start with one of these.'}</p>
      <ul key={items?.map((i) => i.text).join('|')}>
        {(items ?? []).map((i, n) => (
          <li key={i.text} style={{ '--i': n } as React.CSSProperties}>
            <button type="button" onClick={() => say(i.text)}><span>{i.text}</span>{i.why && <small>{i.why}</small>}</button>
          </li>
        ))}
      </ul>
    </>
  );
}
