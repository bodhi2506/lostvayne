/** Ends Lostvayne completely. It asks once more, because nobody can say its name afterwards to bring it back. */
import { useState } from 'react';
import { authHeaders } from '../../lib/api';

export function SwitchOff() {
  const [sure, setSure] = useState(false), [said, setSaid] = useState('');
  const off = async () => {
    const r = await fetch('/v1/ultron/off', { method: 'POST', headers: authHeaders() }).catch(() => null);
    setSaid(r?.ok ? 'Switching off. This window closes in a moment.' : 'That did not work. Use “Stop Lostvayne” in its folder.');
  };
  return (
    <div className="lv-off">
      <button type="button" className="jv-reset" data-sure={sure} disabled={!!said} onBlur={() => setSure(false)} onClick={() => (sure ? void off() : setSure(true))}>
        {sure ? 'Yes, switch it off' : 'Switch Lostvayne off'}
      </button>
      <p role="status">{said || 'Closes the window, the widget and its ears. Start it again with its shortcut.'}</p>
    </div>
  );
}
