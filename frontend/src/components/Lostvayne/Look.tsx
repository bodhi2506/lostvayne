/** The part of the settings that changes the world around the dragon. Every change shows at once on the page beside it. */
import { type Look, LOOK, NIGHTS, READY, readyOf, SIZE, surprise } from '../../lib/look';

export function Choice<T extends string | number>({ label, value, all, choose }: { label: string; value: T; all: [T, string][]; choose: (v: T) => void }) {
  const move = (e: React.KeyboardEvent) => {
    const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
    if (!step) return;
    e.preventDefault();
    e.stopPropagation();
    const next = (all.findIndex(([v]) => v === value) + step + all.length) % all.length;
    choose(all[next][0]);
    (e.currentTarget.children[next] as HTMLElement).focus();
  };
  return (
    <div className="lv-choice">
      <span>{label}</span>
      <div role="radiogroup" aria-label={label} onKeyDown={move}>
        {all.map(([v, name]) => (
          <button key={v} type="button" role="radio" aria-checked={v === value} tabIndex={v === value ? 0 : -1} onClick={() => choose(v)}>{name}</button>
        ))}
      </div>
    </div>
  );
}

export function LookEditor({ look, change }: { look: Look; change: (l: Look) => void }) {
  const set = (part: Partial<Look>) => change({ ...look, ...part }), ready = readyOf(look);
  return (
    <>
      <fieldset>
        <legend>Ready-made looks</legend>
        <div className="lv-cards">
          {READY.map((r) => {
            const l = { ...LOOK, ...r.look };
            return (
              <button key={r.name} type="button" aria-pressed={ready === r.name} onClick={() => change({ ...l, text: look.text, words: look.words })}>
                {l.world !== 'plain' && <img src="/scene/sky.webp" alt="" style={{ filter: `hue-rotate(${NIGHTS[l.night].turn}deg) brightness(1.25)` }} />}
                {l.hero === 'none' ? <i /> : <img className="who" src={`/scene/${l.hero === 'battle' ? 'unleashed' : 'warden'}.webp`} alt="" />}
                <b>{r.name}</b>
                <small>{r.about}</small>
              </button>
            );
          })}
        </div>
        <button type="button" className="jv-reset lv-surprise" onClick={() => change(surprise(look))}>Surprise me</button>
      </fieldset>

      <Choice label="Character" value={look.hero} choose={(hero) => set({ hero })} all={[['mode', 'Mode decides'], ['calm', 'Calm'], ['battle', 'Battle form'], ['none', 'Nobody']]} />
      <Choice label="World behind it" value={look.world} choose={(world) => set({ world })} all={[['kingdom', 'Fallen kingdom'], ['sky', 'Only sky'], ['plain', 'Plain dark']]} />

      <div className="lv-choice">
        <span>Colour of the night</span>
        <div className="lv-nights" role="group" aria-label="Colour of the night">
          {(Object.keys(NIGHTS) as Look['night'][]).map((n) => (
            <button key={n} type="button" aria-pressed={look.night === n} aria-label={NIGHTS[n].name} title={NIGHTS[n].name} onClick={() => set({ night: n })}
              style={{ '--sw': n === 'mode' ? 'var(--acc)' : `hsl(${270 + NIGHTS[n].turn} 78% 52%)` } as React.CSSProperties} className={n === 'mode' ? 'mode' : ''} />
          ))}
          <output>{NIGHTS[look.night].name}</output>
        </div>
      </div>

      <Choice label="Lightning and cut-ins" value={look.storm} choose={(storm) => set({ storm })} all={[['full', 'Full storm'], ['gentle', 'Gentle'], ['off', 'Off, saves power']]} />

      <label>
        Size of the dragon <output>{look.dragon} %</output>
        <input type="range" min={SIZE.min} max={SIZE.max} step="5" value={look.dragon} onChange={(e) => set({ dragon: Number(e.target.value) })} />
      </label>

      <label className="jv-check">
        <input type="checkbox" checked={look.pet} onChange={(e) => set({ pet: e.target.checked })} />
        The spirit of the sin above the sword: it shows the work and plays Full Counter
      </label>
      <label className="jv-check">
        <input type="checkbox" checked={look.letters} onChange={(e) => set({ letters: e.target.checked })} />
        Big letters behind the dragon
      </label>
      {look.letters && (
        <label>
          Your own words, with commas between them
          <input value={look.words} maxLength={80} placeholder="Wrath, Lostvayne, Full Counter, Dragon" onChange={(e) => set({ words: e.target.value })} />
        </label>
      )}

      <Choice label="Size of the text" value={look.text} choose={(text) => set({ text })} all={[[100, 'Normal'], [112, 'Large'], [125, 'Very large']]} />
    </>
  );
}
