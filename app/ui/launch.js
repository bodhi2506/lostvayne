// The launch page. The dragon grows, and the seals of the seven sins ignite one by one, as the real start goes on.
import { DragonOrb, SealRing, Storm } from './dragon.js';

const invoke = window.__TAURI__?.core?.invoke ?? (async () => ({})); // in a plain browser it only shows the picture
const $ = (id) => document.getElementById(id);
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
const TIPS = [
  ['Say “Lost Vein”', 'to wake it, or clap twice'],
  ['Say “stop”', 'and it is quiet at once'],
  ['Say “wait a sec”', 'when somebody talks to you, and “I’m back” to go on'],
  ['Press Ctrl+Alt+M', 'to close the microphone'],
  ['Turn the mouse wheel', 'over the small dragon to make it bigger or smaller'],
];
const SILENT_MS = 30000; // the assistant writes its first news within a few seconds

let goal = 0.04, shown = 0, wokeAt = Infinity, failed = false, begun = performance.now(), leaving = false;

const canvas = $('dragon');
const orb = DragonOrb.create(canvas);
const ringCanvas = $('seals'), seals = new SealRing(ringCanvas.getContext('2d'));
let last = 0, frozenUntil = 0;
function draw(now) {
  requestAnimationFrame(draw);
  if (now - last < 30 || document.hidden) return; // 30 pictures a second leave the processor to the start itself
  const dt = Math.min(0.1, (now - last) / 1000), px = Math.round(canvas.clientWidth * Math.min(2, devicePixelRatio));
  last = now;
  if (canvas.width !== px) canvas.width = canvas.height = px;
  shown += (goal - shown) * (1 - Math.exp(-dt * (leaving ? 7 : 1.6)));
  const dpr = Math.min(2, devicePixelRatio), side = Math.round(ringCanvas.clientHeight * dpr), wide = Math.round(ringCanvas.clientWidth * dpr);
  if (ringCanvas.height !== side || ringCanvas.width !== wide) { ringCanvas.width = wide; ringCanvas.height = side; }
  if (now < frozenUntil) return; // the hit: everything holds its breath for a moment
  ringCanvas.getContext('2d').clearRect(0, 0, wide, side);
  if (seals.draw(wide / 2, side / 2, side * 0.39, leaving ? 1 : Math.min(shown, 0.985), now / 1000) && !leaving) sky.strike(0.9);
  orb?.render({
    t: now / 1000, dt, state: failed ? 'error' : 'wake', amp: 0, listen: 0, sinceWake: (now - wokeAt) / 1000, sinceDone: Infinity,
    accent: failed ? '#b13ad2' : '#ff2a1f', pointer: [0, 0], calm, vivid: 0.9, cloud: 0.8, storm: failed ? 0.2 : 0.7, web: 1, scale: 0.92, born: 0.12 + 0.88 * shown,
  });
}
requestAnimationFrame(draw);
// Lightning over the page
const sky = new Storm($('sky'), () => { const b = canvas.getBoundingClientRect(); return [b.x + b.width * (0.2 + 0.6 * Math.random()), b.y + b.height * 0.1]; }, 5);

// The music: a build-up of INTRO seconds, then a part that repeats without a gap until the window opens
const INTRO = 8, LOOP = 32, START = 0.75, SPOKEN_MS = 3300; // by then "Launching Lostvayne" has been said
let wanted = localStorage.getItem('launch-sound') !== 'off', music = null, gone = false, playedAt = 0, mute = false, skipped = false;
const label = () => { $('sound').textContent = `Launch music: ${wanted ? 'on' : 'off'}`; $('sound').setAttribute('aria-pressed', wanted); };
label();
async function play() {
  try {
    const ctx = new AudioContext(), sound = async (f) => ctx.decodeAudioData(await (await fetch(f)).arrayBuffer());
    const [song, hit] = await Promise.all([sound('launch.mp3'), sound('open.mp3')]);
    if (!wanted || gone) return void ctx.close();
    const gain = ctx.createGain(), source = ctx.createBufferSource();
    gain.gain.value = START;
    gain.connect(ctx.destination);
    Object.assign(source, { buffer: song, loop: true, loopStart: INTRO, loopEnd: INTRO + LOOP });
    source.connect(gain);
    source.start();
    playedAt = performance.now();
    music = { ctx, gain, hit };
    setTimeout(() => { if (music && !leaving) sky.strike(1.4); }, INTRO * 1000);
  } catch { mute = true; /* no sound device: the picture is enough */ }
}
function silence(seconds, withHit) {
  if (!music) return;
  const { ctx, gain, hit } = music, now = ctx.currentTime;
  gain.gain.setValueAtTime(gain.gain.value, now);
  gain.gain.linearRampToValueAtTime(0, now + seconds);
  if (withHit) { const h = ctx.createBufferSource(); h.buffer = hit; h.connect(ctx.destination); h.start(); }
  else setTimeout(() => ctx.close(), seconds * 1000 + 100);
  music = null;
}
$('sound').onclick = () => {
  wanted = !wanted;
  localStorage.setItem('launch-sound', wanted ? 'on' : 'off');
  label();
  if (wanted) play(); else silence(0.2);
};
if (wanted) play();
/** Lostvayne may be running already, and then it is ready before the first word: the voice is let finish. A click or a key skips it. */
const spoken = () => !wanted || mute || skipped || (playedAt ? performance.now() - playedAt > SPOKEN_MS : performance.now() - begun > 6000);
addEventListener('pointerdown', (e) => { if (!e.target.closest('button')) skipped = true; });
addEventListener('keydown', () => { skipped = true; });

let tip = 0;
function nextTip() {
  const [what, why] = TIPS[tip++ % TIPS.length], p = $('tip'), b = document.createElement('b');
  p.style.opacity = 0;
  setTimeout(() => { b.textContent = what; p.replaceChildren(b, ` ${why}`); p.style.opacity = 1; }, 450);
}
nextTip();
setInterval(nextTip, 7000);

function fail(why) {
  failed = true;
  document.body.classList.add('failed');
  $('step').textContent = why;
  $('left').textContent = '';
  $('again').hidden = false;
}

$('again').onclick = async () => {
  failed = false; begun = performance.now(); goal = 0.04;
  document.body.classList.remove('failed');
  $('again').hidden = true;
  $('step').textContent = 'Trying again';
  try { await invoke('retry'); } catch (e) { fail(String(e)); }
};

async function look() {
  if (leaving) return;
  let s = {};
  try { s = await invoke('status'); } catch { /* asked again in a moment */ }
  if (s.ready && !spoken()) {
    goal = 0.97;
    $('step').textContent = 'Drawing the sword';
    $('left').textContent = 'Click to skip';
    return;
  }
  if (s.ready) {
    leaving = true;
    $('step').textContent = 'Ready';
    $('left').textContent = '';
    goal = 1;
    setTimeout(() => { // the last seal, wrath: a hit, a held breath, then the wave
      gone = true;
      const now = performance.now();
      wokeAt = now + 170;
      silence(0.35, true);
      sky.strike(1.6);
      if (!calm) { frozenUntil = now + 170; document.body.classList.add('done'); }
    }, calm ? 0 : 700);
    setTimeout(async () => { if (!(await invoke('enter'))) { leaving = false; gone = false; document.body.classList.remove('done'); } }, calm ? 100 : 2000);
    return;
  }
  if (failed && !s.text) return;
  if (s.error) return fail(s.error);
  if (s.text) {
    failed = false;
    goal = Math.max(goal, s.progress);
    if ($('step').textContent !== s.text) $('step').textContent = s.text;
    $('left').textContent = s.left > 4 ? `About ${s.left > 20 ? Math.ceil(s.left / 5) * 5 : s.left} seconds left` : 'Nearly there';
  } else if (performance.now() - begun > SILENT_MS) fail('Lostvayne did not start. Restart the PC if it happens again.');
}
setInterval(look, 350);
look();
