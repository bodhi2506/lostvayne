/** Lostvayne's voice: listen to one, choose it, and set how much of the metal is in it. */
import { useCallback, useEffect, useRef, useState } from 'react';
import { authHeaders } from '../../lib/api';

type Voice = { id: string; name: string; about: string };
type Choice = { voice: string; fx: number; rate: number };
type Voices = Choice & { voices: Voice[]; offline: string };

const json = () => authHeaders({ 'Content-Type': 'application/json' });
const HELLO: Record<string, string> = { hi: 'नमस्ते, मैं लॉस्ट वेन हूँ। बताइए, क्या करना है?', bn: 'নমস্কার, আমি লস্ট ভেইন। বলুন, কী করতে হবে?' };

export function VoicePicker({ onChange }: { onChange: () => void }) {
  const [d, setD] = useState<Voices>(), [playing, setPlaying] = useState(''), [wrong, setWrong] = useState('');
  const audio = useRef<HTMLAudioElement | null>(null), asked = useRef(0);
  const stop = useCallback(() => { asked.current++; audio.current?.pause(); audio.current = null; setPlaying(''); }, []);
  useEffect(() => {
    fetch('/v1/ultron/voice', { headers: authHeaders() }).then((r) => (r.ok ? r.json() : Promise.reject())).then(setD).catch(() => setWrong('The voices could not be loaded.'));
    return stop;
  }, [stop]);

  const save = async (change: Partial<Choice>) => {
    setD((old) => old && { ...old, ...change });
    try {
      const r = await fetch('/v1/ultron/voice', { method: 'POST', headers: json(), body: JSON.stringify(change) });
      if (!r.ok) throw new Error();
      setWrong('');
      onChange();
    } catch {
      setWrong('That could not be saved.');
    }
  };
  const listen = async (v: Voice) => {
    const same = playing === v.id;
    stop();
    if (same || !d) return;
    const mine = ++asked.current;
    setPlaying(v.id);
    try {
      const r = await fetch('/v1/ultron/speak', { method: 'POST', headers: json(), body: JSON.stringify({ text: HELLO[v.id.slice(0, 2)] ?? 'I am Lostvayne. What shall we do today?', voice: v.id, fx: d.fx, rate: d.rate }) });
      if (!r.ok) throw new Error();
      const url = URL.createObjectURL(await r.blob());
      if (mine !== asked.current) return URL.revokeObjectURL(url);
      const a = (audio.current = new Audio(url));
      a.onended = () => { URL.revokeObjectURL(url); if (mine === asked.current) setPlaying(''); };
      await a.play();
    } catch {
      if (mine !== asked.current) return;
      setPlaying('');
      setWrong('This voice needs the internet. “This PC” works without it.');
    }
  };

  return (
    <>
      <div className="lv-voices" role="radiogroup" aria-label="Voice">
        {d?.voices.map((v) => (
          <div key={v.id} className={d.voice === v.id ? 'on' : ''}>
            <button type="button" role="radio" aria-checked={d.voice === v.id} onClick={() => void save({ voice: v.id })}>
              <b>{v.name}</b>
              <small>{v.about}</small>
            </button>
            <button type="button" className={`lv-hear${playing === v.id ? ' on' : ''}`} aria-label={playing === v.id ? `Stop ${v.name}` : `Listen to ${v.name}`} onClick={() => void listen(v)}>
              <i /><i /><i />
            </button>
          </div>
        ))}
      </div>
      {wrong && <p className="lv-wrong" role="alert">{wrong}</p>}
      {d && (
        <>
          <label>
            Metal in the voice <output>{d.fx < 0.05 ? 'none' : `${Math.round(d.fx * 100)}%`}</output>
            <input type="range" min="0" max="1" step="0.05" value={d.fx} onChange={(e) => void save({ fx: Number(e.target.value) })} />
          </label>
          <label>
            Speaking speed <output>{d.rate > 0 ? `+${d.rate}` : d.rate}%</output>
            <input type="range" min="-30" max="30" step="2" value={d.rate} onChange={(e) => void save({ rate: Number(e.target.value) })} />
          </label>
        </>
      )}
      <p className="lv-say">What Lostvayne tells you about your screen is always spoken by this PC, whichever voice you choose.</p>
    </>
  );
}
