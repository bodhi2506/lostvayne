/** What Lostvayne remembers: the folders on this PC, with a way to open and add to them. */
import { useCallback, useEffect, useState } from 'react';
import { authHeaders } from '../../lib/api';

type Folder = { name: string; title: string; notes: number; last: string };
type Memory = { folders: Folder[]; days: number; keep: boolean };

export function MemoryEditor() {
  const [memory, setMemory] = useState<Memory>(), [fact, setFact] = useState(''), [folder, setFolder] = useState(''), [wrong, setWrong] = useState('');
  const ask = useCallback(async (body?: object) => {
    try {
      const r = await fetch('/v1/ultron/context', body ? { method: 'POST', headers: authHeaders({ 'Content-Type': 'application/json' }), body: JSON.stringify(body) } : { headers: authHeaders() });
      const d = await r.json();
      if (r.ok) setMemory(d);
      setWrong(r.ok ? '' : typeof d.detail === 'string' ? d.detail : 'That did not work.');
      return r.ok;
    } catch {
      setWrong('Lostvayne did not answer. Please try again.');
      return false;
    }
  }, []);
  useEffect(() => { void ask(); }, [ask]);
  const save = async () => { if (fact.trim() && (await ask({ fact, folder }))) setFact(''); };

  return (
    <>
      <p className="lv-say">These are folders on this PC that you can open and change. With a question, only the lines that fit it are sent to the model that answers.</p>
      {memory && (
        <ul className="lv-folders">
          {memory.folders.map((f) => (
            <li key={f.name} className={f.name.includes('/') ? 'in' : ''}>
              <b>{f.title}</b><span>{f.notes} {f.notes === 1 ? 'note' : 'notes'}</span>
              {f.last && <small>{f.last}</small>}
            </li>
          ))}
          <li><b>Conversations</b><span>{memory.days} {memory.days === 1 ? 'day' : 'days'}</span></li>
        </ul>
      )}
      <button type="button" className="jv-reset lv-new" onClick={() => void ask({ open: true })}>Open the memory folder</button>
      <label>
        Something to remember
        <input value={fact} maxLength={300} placeholder="For example: I like tea without sugar" onChange={(e) => setFact(e.target.value)}
          onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); void save(); } }} />
      </label>
      <label>
        Where
        <select value={folder} onChange={(e) => setFolder(e.target.value)}>
          <option value="">Lostvayne chooses</option>
          {memory?.folders.map((f) => <option key={f.name} value={f.name}>{f.title}</option>)}
        </select>
      </label>
      {wrong && <p className="lv-wrong" role="alert">{wrong}</p>}
      <button type="button" className="jv-reset" disabled={!fact.trim()} onClick={() => void save()}>Remember this</button>
      <label className="jv-check">
        <input type="checkbox" checked={memory?.keep ?? true} onChange={(e) => void ask({ keep: e.target.checked })} />
        Keep our conversations, only on this PC
      </label>
      <p className="lv-say">You can also say “Remember that ...”, “What do you know about ...?”, “Forget ...” or “Make a project folder for ...”.</p>
    </>
  );
}
