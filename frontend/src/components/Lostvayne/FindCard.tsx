/** What was heard and what was found. It only shows a place: nothing here opens a file. */
export type Found = { id: number; state: 'idle' | 'thinking' | 'clarifying' | 'done' | 'blocked'; heard: string; message: string; files: { name: string; path: string; where: string }[]; folder: string; wait: number };

export const FOUND_LABEL: Record<Found['state'], string> = { idle: '', thinking: 'Looking', clarifying: 'Needs your answer', done: 'Done', blocked: 'Blocked' };

export function FindCard({ found, onPick, onClose }: { found: Found; onPick: (n: number) => void; onClose: () => void }) {
  const choose = found.state === 'clarifying';
  return (
    <section className={`lv-found lv-${found.state}`} aria-label="Finding a file" aria-live="polite">
      <p className="lv-heard">I heard <q>{found.heard}</q></p>
      <p className="lv-verdict">{found.message}</p>
      {found.files.length > 0 && (
        <ol>
          {found.files.map((f, i) => (
            <li key={f.path}>
              {choose ? (
                <button type="button" onClick={() => onPick(i + 1)}><i aria-hidden>{i + 1}</i><b>{f.name}</b>{f.where && <small>in {f.where}</small>}</button>
              ) : (
                <><b>{f.name}</b><code>{f.path}</code></>
              )}
            </li>
          ))}
        </ol>
      )}
      <footer>
        <small>Names only, in {found.folder}. Nothing was opened or sent.</small>
        <button type="button" onClick={onClose}>{choose ? 'Cancel' : 'Close'}</button>
      </footer>
    </section>
  );
}
