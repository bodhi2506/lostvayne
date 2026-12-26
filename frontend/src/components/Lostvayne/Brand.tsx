/** The Lostvayne logo and its icons: blades and diamonds, like the dragon's own spikes. */
import type React from 'react';
import { FINE, FINE_WIDTH, RING_SCALE } from '../../lib/brandShapes';
import { MARKS } from '../../lib/marks';
import type { Beast } from '../../lib/pet';

const Letters = ({ glow }: { glow?: boolean }) => (
  <>
    {FINE.map(({ ch, x, d }, i) => ch !== 'O' && (
      <g key={i} transform={`translate(${x} 0)`}><path className={glow ? '' : 'lv-letter'} d={d} style={{ '--i': i } as React.CSSProperties} /></g>
    ))}
  </>
);
/** The ring of a sin: its beast, bitten into its own tail. The same animal as in the centre. */
const Ring = ({ beast }: { beast: Beast }) => (
  <>
    <path fillRule="evenodd" d={MARKS[beast].d} />
    {MARKS[beast].cores.map(([cx, cy, r], k) => <circle key={k} cx={cx} cy={cy} r={r} style={{ '--k': k } as React.CSSProperties} />)}
  </>
);
const BOX = `-12 -22 ${FINE_WIDTH + 54} 150`, BLADE = `M2 109L${FINE_WIDTH - 6} 112.4L${FINE_WIDTH + 34} 117.5L${FINE_WIDTH - 20} 117.2L2 115Z`;

/**
 * The name. Its letters rise out of a drawn blade, their feet glow like steel in the fire, and light runs along the edge.
 * The O is the ring of the sin that is on, which wakes and turns with what Lostvayne is doing.
 */
export function Wordmark({ beast = 'dragon' }: { beast?: Beast }) {
  return (
    <div className="lv-word" role="img" aria-label="Lostvayne">
      <svg className="glow" viewBox={BOX} aria-hidden="true"><Letters glow /><path d={BLADE} /></svg>
      <svg viewBox={BOX} aria-hidden="true">
        <defs>
          <linearGradient id="lv-metal" gradientUnits="userSpaceOnUse" x1="0" y1="-8" x2="0" y2="104">
            <stop offset="0" style={{ stopColor: '#fffaf3' }} />
            <stop offset=".42" style={{ stopColor: 'color-mix(in srgb,var(--acc) 14%,#f7e6d8)' }} />
            <stop offset=".74" style={{ stopColor: 'color-mix(in srgb,var(--acc) 62%,#ffd9b4)' }} />
            <stop offset="1" style={{ stopColor: 'var(--acc)' }} />
          </linearGradient>
          <linearGradient id="lv-shine"><stop offset="0" stopColor="#fff" stopOpacity="0" /><stop offset=".5" stopColor="#fff" stopOpacity=".95" /><stop offset="1" stopColor="#fff" stopOpacity="0" /></linearGradient>
          <clipPath id="lv-cutout">{FINE.map(({ ch, x, d }, i) => ch !== 'O' && <path key={i} d={d} transform={`translate(${x} 0)`} />)}</clipPath>
        </defs>
        <g fill="url(#lv-metal)"><Letters /></g>
        <g clipPath="url(#lv-cutout)"><rect className="shine" x="-150" y="-20" width="110" height="140" fill="url(#lv-shine)" /></g>
        {FINE.map(({ ch, x }) => ch === 'O' && (
          <g key="ring" transform={`translate(${x} -9) scale(${RING_SCALE})`}>
            <g className="lv-ring">
              <Ring beast={beast} />
            </g>
          </g>
        ))}
        <path className="edge" d={BLADE} />
        <path className="glint" pathLength="1000" d={`M2 109L${FINE_WIDTH - 6} 112.4L${FINE_WIDTH + 34} 117.5`} />
      </svg>
      {[8, 29, 47, 66, 88].map((x, i) => <i key={x} style={{ left: `${x}%`, '--i': i } as React.CSSProperties} />)}
    </div>
  );
}

/** The bar you type in is the sword itself: grip, winged guard, and a short curved blade. */
export function Sword() {
  return (
    <>
      <svg className="lv-blade" viewBox="0 0 1000 64" preserveAspectRatio="none" aria-hidden focusable="false">
        <defs>
          <linearGradient id="lv-steel" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#2a2120" />
            <stop offset=".22" stopColor="#120908" />
            <stop offset=".74" stopColor="#0c0807" />
            <stop offset="1" stopColor="#27322c" />
          </linearGradient>
        </defs>
        <path fill="url(#lv-steel)" d="M0 9C300 6 660 5 1000 0C982 30 940 57 862 57C560 59 250 57 0 55Z" />
        <path className="spine" d="M0 9C300 6 660 5 1000 0" />
        <path className="edge" d="M0 55C250 57 560 59 862 57C940 57 982 30 1000 0" />
        <path className="temper" d="M0 47C250 49 560 51 846 49C905 49 948 32 972 14" />
        <path className="glint" pathLength="1000" d="M0 55C250 57 560 59 862 57C940 57 982 30 1000 0" />
      </svg>
      <svg className="lv-hilt" viewBox="0 0 150 92" aria-hidden focusable="false">
        <path className="grip" d="M0 46L12 33L74 31V61L12 59Z" />
        <path className="wrap" d="M20 33L30 59M32 32.500L42 60M44 32L54 60.500M56 31.500L66 61M30 33L20 59M42 32L32 60M54 32L44 60.500M66 31L56 61" />
        <path className="guard" d="M88 46L78 24L92 14L98 -6L108 12L124 4L118 20L134 24L120 34L128 46L120 58L134 68L118 72L124 88L108 80L98 98L92 78L78 68Z" />
      </svg>
    </>
  );
}

/** The ring around the microphone. */
export function Emblem({ beast = 'dragon' }: { beast?: Beast }) {
  return (
    <svg className="lv-emblem" viewBox="0 0 100 100" aria-hidden focusable="false">
      <Ring beast={beast} />
    </svg>
  );
}

function Icon({ name, children }: { name: string; children: React.ReactNode }) {
  return (
    <svg className={`lv-i lv-i-${name}`} viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinejoin="miter" aria-hidden focusable="false">
      {children}
    </svg>
  );
}

export const LogIcon = () => (
  <Icon name="log">
    <path className="a" d="M9 6h12" />
    <path className="b" d="M9 12h9" />
    <path className="c" d="M9 18h11" />
    <path fill="currentColor" stroke="none" d="M4 3.6 6.2 6 4 8.4 1.8 6zM4 9.6 6.2 12 4 14.4 1.8 12zM4 15.6 6.2 18 4 20.4 1.8 18z" />
  </Icon>
);

export const TuneIcon = () => (
  <Icon name="tune">
    <path d="M2 8h20M2 16h20" />
    <path className="a" fill="var(--icon-back,#000)" d="M15.5 4.6 18.6 8l-3.1 3.4L12.4 8z" />
    <path className="b" fill="var(--icon-back,#000)" d="M8.5 12.6 11.6 16l-3.1 3.4L5.4 16z" />
  </Icon>
);

export const CloseIcon = () => (
  <Icon name="close">
    <path d="M4.5 4.5 19.5 19.5M19.5 4.5 4.5 19.5" />
  </Icon>
);

export const SendIcon = () => (
  <Icon name="send">
    <path d="M2.5 12H13" />
    <path fill="currentColor" stroke="none" d="M10 4.5 22.5 12 10 19.5 13.2 12z" />
  </Icon>
);

export const StopIcon = () => (
  <Icon name="stop">
    <path fill="currentColor" stroke="none" d="M12 4.5 19.5 12 12 19.5 4.5 12z" />
  </Icon>
);

export const MicIcon = ({ off = false }: { off?: boolean }) => (
  <Icon name={off ? 'mic-off' : 'mic'}>
    <path d="M12 2.5 15.5 5v6.5L12 14.5 8.5 11.5V5z" />
    <path d="M5 10.5v2L12 18.5l7-6v-2M12 18.5V22" />
    {off ? <path d="M3 3l18 18" /> : <path className="a" d="M2 7v5M22 7v5" />}
  </Icon>
);
