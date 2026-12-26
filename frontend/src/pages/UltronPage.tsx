import { useCallback, useEffect, useRef, useState } from 'react';
import type React from 'react';
import { useNavigate } from 'react-router';
import { CloseIcon, Emblem, LogIcon, MicIcon, SendIcon, StopIcon, Sword, TuneIcon, Wordmark } from '../components/Lostvayne/Brand';
import { CSS } from '../components/Lostvayne/styles';
import { authHeaders, synthesizeSpeech, transcribeAudio, type TranscriptionResult } from '../lib/api';
import { Storm } from '../lib/storm';
import { LookEditor } from '../components/Lostvayne/Look';
import { MemoryEditor } from '../components/Lostvayne/Memory';
import { Companion } from '../components/Lostvayne/Companion';
import { FindCard, FOUND_LABEL, type Found } from '../components/Lostvayne/FindCard';
import { VoicePicker } from '../components/Lostvayne/Voices';
import type { Beast, Mood } from '../lib/pet';
import { NAMES } from '../lib/marks';
import { forCloud, PRIVATE } from '../lib/privacy';
import { ModeEditor, nameOf, SealPicker, sinOf, useModes } from '../components/Lostvayne/Modes';
import { Panels } from '../components/Lostvayne/Figure';
import { type Cut, CutIn, Stage } from '../components/Lostvayne/Stage';
import { Medallion } from '../components/Lostvayne/Own';
import { Starters } from '../components/Lostvayne/Starters';
import { SwitchOff } from '../components/Lostvayne/SwitchOff';
import { cleanLook, LOOK, type Look, tone, turnOf } from '../lib/look';
import { DIP_MS, isAnswer, isBack, isUnfinished, joinWords, listenFor, NEVER_MIND, tailOf, wantsHold } from '../lib/listening';
import { drawSphere, fire, makeMesh } from '../lib/neuralSphere';
import { DragonOrb } from '../lib/dragonOrb';
import { NeuralOrb } from '../lib/neuralOrb';
import { OrbParams, demoFrame, resolveOrbState, splitStatusFrames, type Effort, type OrbEvent, type OrbState } from '../lib/orbStates';

/**
 * Lostvayne voice mode — a holographic HUD around a reactive core.
 * Loop: listen (browser VAD) -> transcribe -> stream reply (OmniRoute cloud
 * combo, local model as backup) -> speak sentence by sentence -> listen.
 * Rings are SVG rotated by CSS (GPU, crisp at any DPI); the core is the v3
 * neural orb (WebGL, lib/neuralOrb.ts), with the classic canvas web as fallback.
 */

type Phase = 'idle' | 'listening' | 'thinking' | 'speaking';
type Line = { role: 'user' | 'ultron' | 'system'; text: string; meta?: string };

const ACCENTS = {
  ultron: { label: 'Wrath red', c: '#ff2a1f' },
  neon: { label: 'Neon blue', c: '#2f9bff' },
  arc: { label: 'Arc cyan', c: '#3ee6ff' },
  crimson: { label: 'Crimson', c: '#ff4d5e' },
  gold: { label: 'Meliodas gold', c: '#ffc247' },
  emerald: { label: 'Lostvayne green', c: '#3dffa8' },
  violet: { label: 'Hellblaze violet', c: '#b388ff' },
} as const;
type Accent = keyof typeof ACCENTS;

const KOKORO_VOICES = [
  ['bm_george', 'George — British male'],
  ['bm_lewis', 'Lewis — British male'],
  ['bf_emma', 'Emma — British female'],
  ['bf_isabella', 'Isabella — British female'],
  ['am_adam', 'Adam — American male'],
  ['am_michael', 'Michael — American male'],
  ['af_heart', 'Heart — American female'],
  ['af_bella', 'Bella — American female'],
] as const;

type Settings = {
  accent: Accent;
  ears: 'browser' | 'whisper'; // browser = Edge/Chrome cloud recognition, live + fast
  lang: 'en-IN' | 'en-GB' | 'en-US' | 'hi-IN';
  engine: 'ultron' | 'browser' | 'kokoro';
  browserVoice: string; // '' = best British voice available
  kokoroVoice: string;
  rate: number;
  model: 'ultron-free' | 'qwen3.5:2b';
  replyStyle: 'short' | 'detailed';
  callMe: string;
  creator: string; // used only on this PC, never sent to the cloud model
  wakeWord: boolean;
  sensitivity: number; // 1 (noisy room) .. 5 (quiet room)
  pauseMs: number; // silence that ends your sentence
  panel: boolean; // what is used on this PC, and how Lostvayne runs: folded away until you want it
  findFiles: boolean; // "find the budget file" is answered on this PC, without any model
  bargeIn: boolean; // talking while Lostvayne speaks interrupts it
  orb: 'dragon' | 'neural' | 'classic'; // dragon = the 3D ring, neural = particle cloud (both WebGL), classic = filament web
  look: Look; // the world around it
};

const DEFAULTS: Settings = {
  accent: 'ultron',
  ears: 'whisper',
  lang: 'en-IN',
  engine: 'ultron',
  browserVoice: '',
  kokoroVoice: 'bm_george',
  rate: 1.05,
  model: 'ultron-free',
  replyStyle: 'short',
  callMe: import.meta.env.VITE_ULTRON_CALL_ME || 'sir',
  creator: '',
  wakeWord: false,
  sensitivity: 3,
  pauseMs: 900,
  panel: false,
  findFiles: false,
  bargeIn: true,
  orb: 'dragon',
  look: LOOK,
};

type Tab = 'modes' | 'look' | 'voice' | 'memory';
const TABS: [Tab, string][] = [['modes', 'Modes'], ['look', 'Look'], ['voice', 'Voice'], ['memory', 'Memory']];
const STORM = { full: 1, gentle: 0.5, off: 0 }; // how much of the lightning is left

const LOCAL_MODEL = 'qwen3.5:2b';
const MORE_MS = 1800; // how much longer an unfinished sentence may pause
const ASKED = /(?:\?|\bsay (?:yes|send|open)\b[^.?!]*[.!]?)\s*$/i; // Lostvayne's last words want an answer
const ANSWER_MS = 60000; // a question can be answered this long without the wake word
const SHORT_PAUSE_MS = 450; // enough after a one or two word answer
const BARGE_MS = 220; // talking over Lostvayne this long stops it
const MAX_UTTERANCE_MS = 20000;
const IDLE_RECORDER_RESET_MS = 12000;
const HISTORY_LIMIT = 16;
const FOLLOW_UP_MS = 30000; // wake word needed again after 30 s of quiet
// Saying just one of these while Lostvayne talks stops it, with no reply.
const STOP_WORDS = /^\s*(ok(ay)?\s+)?((ultron|lost ?(vayne|vein|vain|vane))\s+)?(stop|wait|hold on|enough|shut up|quiet|ruko|bas|chup)\b[\s.!,]*(ultron|lost ?(vayne|vein|vain|vane)|please)?[\s.!]*$/i;
const THRESHOLDS = [0.035, 0.026, 0.018, 0.012, 0.008];

function loadSettings(): Settings {
  try {
    const saved = JSON.parse(localStorage.getItem('ultron.settings') || '{}');
    // Lostvayne -> Lostvayne: move old saved settings onto Lostvayne's voice and colour once.
    if (saved.ultron !== 2) Object.assign(saved, { ultron: 2, engine: 'ultron', accent: 'ultron' });
    // Browser recognition kept dropping out ("network") and can't be interrupted then: move to the offline ears once.
    if (saved.earsV !== 2) Object.assign(saved, { earsV: 2, ears: 'whisper' });
    if (saved.pauseMs === 1600) delete saved.pauseMs; // the old, slow default
    if (saved.callMe === 'sir') delete saved.callMe; // the old default, not a choice
    if (!localStorage.getItem('lostvayne.dragon')) {
      delete saved.orb; // everyone meets the dragon once; the choice in Settings counts from then on
      localStorage.setItem('lostvayne.dragon', '1');
    }
    return { ...DEFAULTS, ...saved, look: cleanLook(saved.look) };
  } catch {
    return DEFAULTS;
  }
}

/** "approved:open_url" -> "Open url (approved)"; {"query": "x"} -> query: x */
function plainName(tool: string): string {
  const [last, ...first] = tool.split(':').reverse();
  const name = last.replace(/_/g, ' ');
  return name.charAt(0).toUpperCase() + name.slice(1) + (first.length ? ` (${first.join(', ')})` : '');
}
function plainArgs(args: string): string {
  try {
    return Object.entries(JSON.parse(args) as Record<string, unknown>)
      .map(([k, v]) => `${k.replace(/_/g, ' ')}: ${typeof v === 'string' ? v : JSON.stringify(v)}`)
      .join('\n');
  } catch {
    return args; // cut short in the log
  }
}

type Link = 'up' | 'waking' | 'off';
const newTurn = (): string => `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 8)}`;

function systemPrompt(s: Settings): string {
  const length =
    s.replyStyle === 'short'
      ? 'Reply in one to three short spoken sentences.'
      : 'Reply thoroughly but conversationally, in short spoken sentences.';
  const language =
    s.lang === 'hi-IN'
      ? 'Reply in simple Hindi written in Latin letters (Hinglish).'
      : 'Always reply in English, even if the user mixes in Hindi words.';
  return (
    'Your name is Lostvayne: a calm, courteous, precise and quietly witty personal AI assistant. You are speaking out loud. ' +
    'Never call yourself Nemotron, Qwen, Gemma or any model name, and never mention NVIDIA, Google or who trained you. ' +
    'If asked who you are or who made you, say exactly: I am Lostvayne, an Artificial Intelligence created by your creator. ' +
    'Speech-to-text can mishear; if a request looks garbled, briefly ask the user to repeat it. ' +
    `${language} ${length} Never use markdown, lists, code blocks or emoji. ` +
    (s.callMe ? `Address the user as "${s.callMe}" occasionally. ` : '') +
    `The current time is ${new Date().toLocaleString()}.`
  );
}

function cleanForSpeech(text: string, creator = ''): string {
  const by = creator ? `created by ${creator}` : 'created by my creator';
  return text
    .replace(/<think>[\s\S]*?(<\/think>|$)/g, '')
    // ponytail: Nemotron ignores persona prompts (verified against NVIDIA's API
    // directly), so rename it in the output. Swap models if this ever leaks.
    .replace(/\b(a |an )?(large )?language model (called |named )?Nemotron\b/gi, 'Lostvayne')
    .replace(/\bNemotron\b/gi, 'Lostvayne')
    .replace(/\b(a |an )?(large )?language model\b/gi, 'an Artificial Intelligence')
    .replace(/\b(trained|created|made|developed|built) by (the )?(researchers |team )?(from |at )?NVIDIA( researchers| team)?/gi, by)
    // Creator name is applied here, on this PC only; the cloud model never sees it.
    .replace(/\b(created |made |built )?by (your|my|the user's) creator\b/gi, by)
    .replace(/\bbuilt on Lostvayne\b/gi, by)
    .replace(/(?<![\\/.\w])ultron\b(?![-\\/.]\w)/gi, 'Lostvayne')
    .replace(/[*_#`>~]/g, '')
    .replace(/\[(.*?)\]\(.*?\)/g, '$1')
    .replace(/\s+/g, ' ')
    .trim();
}

/** Yields content deltas (and the serving model) from an OpenAI-style SSE stream. */
async function* streamTokens(url: string, body: object, signal: AbortSignal, headers: HeadersInit = {}) {
  const res = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...headers },
    body: JSON.stringify({ ...body, stream: true }),
    signal,
  });
  if (!res.ok || !res.body) throw new Error(`${url} → ${res.status}`);
  const reader = res.body.getReader();
  const dec = new TextDecoder();
  let buf = '';
  for (;;) {
    const { done, value } = await reader.read();
    if (done) return;
    buf += dec.decode(value, { stream: true });
    const lines = buf.split('\n');
    buf = lines.pop() || '';
    for (const line of lines) {
      if (!line.startsWith('data: ')) continue;
      const data = line.slice(6).trim();
      if (data === '[DONE]') return;
      try {
        const j = JSON.parse(data);
        if (j.error) throw new Error(j.error.message || 'stream error');
        const delta = j.choices?.[0]?.delta?.content;
        if (delta) yield { delta: delta as string, model: (j.model as string) || '' };
      } catch (e) {
        if (e instanceof SyntaxError) continue;
        throw e;
      }
    }
  }
}

/** Lostvayne's voice from the local server (deep neural voice + metallic effect). */
async function ultronSpeech(text: string, signal?: AbortSignal): Promise<Blob> {
  const r = await fetch('/v1/ultron/speak', {
    method: 'POST',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify({ text: text.slice(0, 1500) }),
    signal,
  });
  if (!r.ok) throw new Error(`voice ${r.status}`);
  return r.blob();
}

/** Of the recognizer's guesses, prefer one containing a word Lostvayne is likely to be told. */
const KNOWN_WORDS = /\b(lost ?vein|claude|jarvis|ollama|telegram|gmail|kolkata)\b/i;
function bestAlternative(result: ArrayLike<{ transcript: string }>): string {
  const all = Array.from(result, (a) => a.transcript);
  return KNOWN_WORDS.test(all[0]) ? all[0] : all.find((t) => KNOWN_WORDS.test(t)) ?? all[0];
}

/** Voiced once, then instant: covers the wait when an answer needs live data. */
const ACK = 'One moment.';
let ackAudio: Promise<Blob> | null = null;
function ackSpeech(): Promise<Blob> {
  ackAudio ??= ultronSpeech(ACK).catch((e) => {
    ackAudio = null;
    throw e;
  });
  return ackAudio;
}

function pickBrowserVoice(name: string): SpeechSynthesisVoice | undefined {
  const voices = speechSynthesis.getVoices();
  if (name) return voices.find((v) => v.name === name);
  // Edge ships natural neural voices; prefer a British male, then any en-GB.
  return (
    voices.find((v) => /Ryan.*Natural|Thomas.*Natural/i.test(v.name)) ||
    voices.find((v) => /en-GB/i.test(v.lang) && /Natural/i.test(v.name)) ||
    voices.find((v) => /George|Ryan/i.test(v.name)) ||
    voices.find((v) => /en-GB/i.test(v.lang)) ||
    voices.find((v) => /^en/i.test(v.lang))
  );
}

export function UltronPage() {
  const navigate = useNavigate();
  const [settings, setSettings] = useState<Settings>(loadSettings);
  const settingsRef = useRef(settings);
  settingsRef.current = settings;
  const [showSettings, setShowSettings] = useState(false);
  const [tab, setTab] = useState<Tab>('modes');
  type Action = { ts: number; channel: string; tool: string; args: string; result: string };
  const [actions, setActions] = useState<Action[] | null>(null);
  const openActions = useCallback(() => {
    setActions([]);
    fetch('/v1/ultron/actions?limit=150', { headers: authHeaders() })
      .then((r) => (r.ok ? r.json() : { actions: [] }))
      .then((d) => setActions(d.actions))
      .catch(() => setActions([]));
  }, []);

  const [phase, setPhase] = useState<Phase>('idle');
  const [log, setLog] = useState<Line[]>([]);
  const [draft, setDraft] = useState('');
  const [stats, setStats] = useState({ firstWord: 0, served: '—' });
  const [apps, setApps] = useState<Array<{ app: string; minutes: number }>>([]);
  type Finding = { severity: string; title: string; target: string; detail: string };
  type Bounty = { active: string | null; in_scope?: string[]; counts?: Record<string, number>; findings?: Finding[] };
  const [bounty, setBounty] = useState<Bounty>({ active: null });

  // Active bug-bounty session + findings, refreshed often (they grow during recon).
  useEffect(() => {
    const load = () =>
      fetch('/v1/ultron/bugbounty', { headers: authHeaders() })
        .then((r) => (r.ok ? r.json() : null))
        .then((d) => d && setBounty(d))
        .catch(() => undefined);
    load();
    const id = setInterval(load, 15000);
    return () => clearInterval(id);
  }, []);

  // Today's top apps from the local tracker, refreshed each minute.
  useEffect(() => {
    const load = () =>
      fetch('/v1/ultron/apps', { headers: authHeaders() })
        .then((r) => (r.ok ? r.json() : null))
        .then((d) => d && setApps(d.apps.slice(0, 3)))
        .catch(() => undefined);
    load();
    const id = setInterval(load, 60000);
    return () => clearInterval(id);
  }, []);
  const [now, setNow] = useState(() => new Date());
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([]);

  const canvasRef = useRef<HTMLCanvasElement>(null);
  const logRef = useRef<HTMLDivElement>(null);
  const phaseRef = useRef<Phase>('idle');
  const levelRef = useRef(0);
  // What the orb reacts to beyond the phase: effort and tools from the brain's
  // status frames, and one-off beats (performance.now() times).
  const orbRef = useRef({ effort: 'easy' as Effort, tools: 0, wakeAt: -Infinity, doneAt: -Infinity, errorAt: -Infinity, counterAt: -Infinity });
  // Lightning behind the page: now and then, when it wakes, and when you cut it off
  const [cut, setCut] = useState<Cut>(null);
  const skyRef = useRef<Storm | null>(null);
  /** The page answers with a blow: as strong as the user wants it. */
  const blow = useCallback((panel: Cut, power: number, flash: boolean) => {
    const storm = settingsRef.current.look.storm;
    if (storm === 'off') return;
    if (flash && storm === 'full') skyRef.current?.burst(power);
    else skyRef.current?.strike(power * STORM[storm]);
    setCut(panel);
  }, []);
  const { modes, mode, send: sendMode, news: modeNews, take: takeModes } = useModes((m) => blow({ kind: 'mode', key: Date.now(), mode: m }, 0.8, true));
  const look = settings.look, turn = turnOf(look.night, mode?.accent ?? '#ff2a1f');
  // What the companion acts out: the same things the dragon shows, in its own way
  const spokeRef = useRef(-Infinity);
  const petLive = useRef(() => {
    const o = orbRef.current, p = phaseRef.current, t = performance.now(), level = Math.min(1, levelRef.current);
    if (p === 'listening' && level > 0.16) spokeRef.current = t;
    const mood: Mood = linkRef.current === 'off' ? 'sleep' : foundRef.current?.state === 'clarifying' ? 'ask' : t - o.errorAt < 3500 ? 'error' : o.tools > 0 ? 'work'
      : p === 'thinking' ? 'think' : p === 'speaking' ? 'speak' : t - o.doneAt < 1300 ? 'done' : t - spokeRef.current < 1100 ? 'listen' : 'idle';
    return { mood, level };
  });
  const nightRef = useRef(turn);
  nightRef.current = turn;
  const accentRef = useRef('');
  accentRef.current = mode?.accent ?? '';
  const beast = (mode?.beast ?? 'dragon') as Beast;
  const beastRef = useRef<Beast>(beast);
  beastRef.current = beast;
  if (mode) settingsRef.current = { ...settings, replyStyle: mode.length === 'detailed' ? 'detailed' : 'short' }; // the mode decides how much it says
  const skyCanvas = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    if (!skyCanvas.current) return;
    const target = (): [number, number] => {
      const b = canvasRef.current?.getBoundingClientRect();
      return b ? [b.x + b.width * (0.3 + 0.4 * Math.random()), b.y + b.height * 0.22] : [window.innerWidth / 2, window.innerHeight / 3];
    };
    const sky = new Storm(skyCanvas.current, target, 12);
    skyRef.current = sky;
    return () => sky.stop();
  }, []);
  useEffect(() => {
    if (skyRef.current) Object.assign(skyRef.current, { colour: tone(turn, 265, 1, 0.735), deep: tone(turn, 270, 0.8, 0.55) });
  }, [turn]);
  const orbBeat = useCallback((beat: 'wakeAt' | 'doneAt' | 'errorAt') => {
    if (beat === 'wakeAt') blow({ kind: 'eyes', key: Date.now() }, 1, false);
    orbRef.current[beat] = performance.now();
  }, [blow]);

  // Full Counter: you cut it off, and the blow comes back as a shockwave.
  const [countered, setCountered] = useState(false);
  const counterTimer = useRef<number | undefined>(undefined);
  const fullCounter = useCallback(() => {
    orbRef.current.counterAt = performance.now();
    blow({ kind: 'strike', key: Date.now() }, 1, true);
    setCountered(true);
    window.clearTimeout(counterTimer.current);
    counterTimer.current = window.setTimeout(() => setCountered(false), 1300);
  }, [blow]);
  useEffect(() => () => window.clearTimeout(counterTimer.current), []);

  // Is the app behind this page there? off: not running; waking: started, not ready yet.
  const [link, setLinkState] = useState<Link>('up');
  const linkRef = useRef<Link>('up');
  const setLink = useCallback((l: Link) => {
    linkRef.current = l;
    setLinkState(l);
  }, []);

  const ctxRef = useRef<AudioContext | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const micAnalyserRef = useRef<AnalyserNode | null>(null);
  const outAnalyserRef = useRef<AnalyserNode | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const vadRef = useRef({ floor: 0.01, aboveSince: 0, belowSince: 0, loud: 0, last: 0, speech: false, speechStart: 0, recStart: 0, echo: 0.01 });

  const askedRef = useRef(false); // Lostvayne just asked something
  const heldRef = useRef(''); // words of a sentence that isn't finished yet
  const heldTimer = useRef<number | undefined>(undefined);
  const writingRef = useRef<Promise<void>>(Promise.resolve()); // recordings are written down in order
  const waitingRef = useRef(0); // recordings not written down yet
  const insistRef = useRef(false); // only noise interrupted this question: don't let noise do it again
  const turnRef = useRef(newTurn()); // recordings with the same id are one sentence
  const [muted, setMuted] = useState(false);
  const mutedRef = useRef(false);
  const mutedUntil = useRef(0); // ignore older news about it for a moment
  const [onHold, setOnHold] = useState(false); // "wait a sec": you are talking to somebody else
  const holdRef = useRef(false);
  const interruptedRef = useRef(''); // the question that was cut off by it
  const wordsIdRef = useRef(0); // goes up when words still being written down no longer matter
  const questionRef = useRef(''); // what is being answered, until the answer or a tool has started
  const lastAskedRef = useRef('');
  const replyRef = useRef(''); // the answer so far, remembered if you cut it off
  const tickerRef = useRef<ScriptProcessorNode | null>(null);
  const vadTickRef = useRef<(t: number) => void>(() => {});
  const abortRef = useRef<AbortController | null>(null); // null: no answer is being made
  const sourceRef = useRef<AudioBufferSourceNode | null>(null);
  const historyRef = useRef<Array<{ role: string; content: string }>>([]);
  const runIdRef = useRef(0);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const recogRef = useRef<any>(null);
  const heardRef = useRef<(said: string) => void>(() => {});
  const awakeRef = useRef(0); // follow-ups skip the wake word until this time
  const spokenRef = useRef(''); // reply currently being spoken (echo filter)
  const spokeAtRef = useRef(0); // when Lostvayne last finished speaking
  const netErrRef = useRef(0); // consecutive "network" errors from the recognizer
  const bargeRef = useRef<() => void>(() => {}); // stop speaking + listen (set below)
  const [awakeUntil, setAwakeUntil] = useState(0);
  const [heardLive, setHeardLive] = useState('');

  const update = (patch: Partial<Settings>) =>
    setSettings((s) => {
      const next = { ...s, ...patch };
      try {
        localStorage.setItem('ultron.settings', JSON.stringify(next));
      } catch {
        /* private mode: settings just don't persist */
      }
      return next;
    });

  const go = useCallback((p: Phase) => {
    phaseRef.current = p;
    setPhase(p);
  }, []);

  const say = useCallback((line: Line) => setLog((l) => [...l.slice(-60), line]), []);

  // ---------------------------------------------------------------- recording
  const startRecorder = useCallback(() => {
    const stream = streamRef.current;
    if (!stream) return;
    const old = recorderRef.current;
    if (old && old.state !== 'inactive') {
      old.ondataavailable = null;
      old.stop();
    }
    const mime = MediaRecorder.isTypeSupported('audio/webm;codecs=opus') ? 'audio/webm;codecs=opus' : '';
    const rec = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined);
    const chunks: Blob[] = [];
    chunksRef.current = chunks;
    rec.ondataavailable = (e) => e.data.size && chunks.push(e.data);
    rec.start();
    recorderRef.current = rec;
    Object.assign(vadRef.current, { speech: false, aboveSince: 0, belowSince: 0, recStart: performance.now() });
  }, []);

  const stopRecorder = useCallback(
    () =>
      new Promise<Blob | null>((resolve) => {
        recogRef.current?.abort();
        recogRef.current = null;
        const rec = recorderRef.current;
        const chunks = chunksRef.current; // the next recording may start before this one has closed
        recorderRef.current = null;
        if (!rec || rec.state === 'inactive') return resolve(null);
        rec.onstop = () => resolve(new Blob(chunks, { type: rec.mimeType || 'audio/webm' }));
        rec.stop();
      }),
    [],
  );

  /**
   * True when *heard* is most likely Lostvayne's own voice coming back through
   * the mic: it overlaps the reply being spoken (or just spoken).
   * ponytail: word-overlap heuristic; headphones avoid echo entirely.
   */
  const isEcho = useCallback((heard: string): boolean => {
    const recent = phaseRef.current === 'speaking' || phaseRef.current === 'thinking' || Date.now() - spokeAtRef.current < 1500;
    if (!recent) return false;
    // After Lostvayne stops, a short answer like "send"/"cancel" is the user,
    // even though the draft read-back contains those words.
    if (phaseRef.current === 'listening' && /^\s*(send|yes|yeah|ok|cancel|no|nope|haan|nahi|stop)\b/i.test(heard)) return false;
    const reply: string[] = spokenRef.current.toLowerCase().match(/[a-z0-9']+/g) ?? [];
    const all: string[] = heard.toLowerCase().match(/[a-z0-9']+/g) ?? [];
    // Ignore little words ("the", "to", "it") that match any reply.
    const words = all.filter((w) => w.length > 3);
    if (!words.length) return all.length > 0 && all.every((w) => reply.includes(w));
    if (!reply.length) return false;
    // Loose match: recognizers mishear our own voice ("Draft saved" -> "Draft
    // safe"), so a word counts if a reply word shares its first 4 letters.
    const inReply = (w: string) => reply.some((r) => r === w || (w.length >= 4 && r.startsWith(w.slice(0, 4))));
    return words.filter(inReply).length / words.length >= 0.5;
  }, []);

  /**
   * Cut Lostvayne's own words out of what was heard, keeping the user's. isEcho
   * judges the whole utterance, so when you talk over the tail of a reply the
   * mix ("…I said bug bounty. Could you please repeat the request…") slips
   * through. Any run of 3+ words that also runs in the reply is echo.
   */
  const stripEcho = useCallback((heard: string): string => {
    const recent = phaseRef.current === 'speaking' || phaseRef.current === 'thinking' || Date.now() - spokeAtRef.current < 4000;
    if (!recent) return heard;
    const norm = (w: string) => w.toLowerCase().replace(/[^a-z0-9']/g, '');
    const reply = (spokenRef.current.match(/\S+/g) ?? []).map(norm).filter(Boolean);
    const toks = heard.match(/\S+/g) ?? [];
    const words = toks.map(norm);
    const same = (a: string, b: string) => a === b || (a.length >= 4 && b.startsWith(a.slice(0, 4)));
    const cut = new Array(toks.length).fill(false);
    for (let i = 0; i < toks.length; i++) {
      for (let j = 0; j < reply.length; j++) {
        let k = 0;
        while (i + k < toks.length && j + k < reply.length && same(words[i + k], reply[j + k])) k++;
        if (k >= 3) for (let n = i; n < i + k; n++) cut[n] = true;
      }
    }
    return toks.filter((_, n) => !cut[n]).join(' ');
  }, []);

  /**
   * Always-on browser speech recognition (Edge: Azure, Chrome: Google): one
   * continuous session for as long as the mic is on, also while Lostvayne talks.
   * Words accumulate until you pause for `pauseMs`, so a short breath mid-
   * sentence doesn't cut you off. Returns false when unsupported (→ Whisper).
   */
  const startRecognition = useCallback((): boolean => {
    if (recogRef.current) return true; // already listening
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const w = window as any;
    const SR = w.SpeechRecognition || w.webkitSpeechRecognition;
    if (!SR) return false;
    const r = new SR();
    r.lang = settingsRef.current.lang;
    r.interimResults = true;
    r.continuous = true;
    r.maxAlternatives = 4;
    let final = '';
    let interim = '';
    let failed = false;
    let retryMs = 0;
    let timer: number | undefined;
    const commit = () => {
      timer = undefined;
      const said = stripEcho(`${final} ${interim}`.replace(/\s+/g, ' ').trim());
      final = '';
      interim = '';
      setHeardLive('');
      if (said && !isEcho(said)) heardRef.current(said);
    };
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    r.onresult = (e: any) => {
      interim = '';
      for (let i = e.resultIndex; i < e.results.length; i++) {
        const t = bestAlternative(e.results[i]);
        if (e.results[i].isFinal) final += ` ${t}`;
        else interim += t;
      }
      const live = `${final} ${interim}`.replace(/\s+/g, ' ').trim();
      if (isEcho(live)) {
        final = '';
        interim = '';
        return;
      }
      netErrRef.current = 0;
      setHeardLive(live);
      // Barge-in: stop Lostvayne the moment you start talking over it, not after
      // your sentence ends. Two words (or "stop"/"wait") so a cough doesn't.
      const p = phaseRef.current;
      if ((p === 'speaking' || p === 'thinking') && settingsRef.current.bargeIn) {
        if (live.split(' ').length >= 2 || STOP_WORDS.test(live)) bargeRef.current();
      }
      window.clearTimeout(timer);
      // The recognizer already waited for a pause before calling a phrase final.
      const settled = final && !interim;
      timer = window.setTimeout(commit, settled ? Math.min(500, settingsRef.current.pauseMs) : settingsRef.current.pauseMs);
    };
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    r.onerror = (e: any) => {
      console.warn('[ultron] speech recognition error:', e.error, e.message);
      if (!['no-speech', 'aborted'].includes(e.error)) {
        setLog((l) => [...l, { role: 'system', text: `Speech recognition: ${e.error}${e.message ? ` (${e.message})` : ''}` }]);
      }
      if (e.error === 'network' && ++netErrRef.current < 3) {
        retryMs = 1000; // internet blip: retry the browser recognizer first
        return;
      }
      if (['not-allowed', 'service-not-allowed', 'network', 'language-not-supported'].includes(e.error)) {
        failed = true;
        setLog((l) => [...l, { role: 'system', text: `Browser speech recognition unavailable (${e.error}); using local Whisper.` }]);
        setSettings((s) => ({ ...s, ears: 'whisper' }));
        settingsRef.current = { ...settingsRef.current, ears: 'whisper' };
      }
    };
    r.onend = () => {
      if (recogRef.current === r) recogRef.current = null;
      if (!streamRef.current) {
        window.clearTimeout(timer);
        setHeardLive('');
        return;
      }
      if (failed) {
        if (phaseRef.current === 'listening') startRecorder();
        return;
      }
      // Browsers end even "continuous" sessions now and then: restart right
      // away. Words already heard stay pending; the pause timer still fires.
      window.setTimeout(() => startRecognitionRef.current(), retryMs);
      retryMs = 0;
    };
    r.onstart = () => console.info('[ultron] speech recognition listening', r.lang);
    try {
      r.start();
    } catch (e) {
      console.warn('[ultron] speech recognition failed to start:', e);
      return false;
    }
    recogRef.current = r;
    return true;
  }, [isEcho, stripEcho, startRecorder]);
  const startRecognitionRef = useRef(startRecognition);
  startRecognitionRef.current = startRecognition;

  /** Back to listening if the mic is live, else standby. */
  const resume = useCallback(() => {
    if (!streamRef.current) return go('idle');
    go('listening');
    if (settingsRef.current.ears === 'whisper' || !startRecognition()) startRecorder();
  }, [go, startRecognition, startRecorder]);

  // ----------------------------------------------------------------- speaking
  const playKokoro = useCallback(async (blob: Blob, runId: number) => {
    const ctx = ctxRef.current ?? new AudioContext();
    ctxRef.current = ctx;
    if (!outAnalyserRef.current) {
      const out = ctx.createAnalyser();
      out.fftSize = 1024;
      out.connect(ctx.destination);
      outAnalyserRef.current = out;
    }
    const buf = await ctx.decodeAudioData(await blob.arrayBuffer());
    if (runId !== runIdRef.current) return;
    await new Promise<void>((resolve) => {
      const src = ctx.createBufferSource();
      src.buffer = buf;
      src.connect(outAnalyserRef.current!);
      src.onended = () => resolve();
      sourceRef.current = src;
      src.start();
    });
    sourceRef.current = null;
  }, []);

  const playBrowser = useCallback(
    (text: string, runId: number) =>
      new Promise<void>((resolve) => {
        if (runId !== runIdRef.current) return resolve();
        const u = new SpeechSynthesisUtterance(text.replace(/lostvayne/gi, 'Lost Vein'));
        const s = settingsRef.current;
        const v = pickBrowserVoice(s.browserVoice);
        if (v) u.voice = v;
        u.rate = s.rate;
        u.onend = u.onerror = () => resolve();
        speechSynthesis.speak(u);
      }),
    [],
  );

  const interrupt = useCallback(() => {
    runIdRef.current++;
    orbRef.current.tools = 0;
    orbRef.current.effort = 'easy';
    // Keep filtering echo of the cut-off reply. (If it had not spoken yet, there is no echo, only you.)
    if (phaseRef.current === 'speaking') spokeAtRef.current = Date.now();
    if (replyRef.current) historyRef.current.push({ role: 'assistant', content: `${replyRef.current.trim()} …` });
    replyRef.current = '';
    questionRef.current = '';
    abortRef.current?.abort();
    abortRef.current = null;
    speechSynthesis.cancel();
    try {
      sourceRef.current?.stop();
    } catch {
      /* already stopped */
    }
    sourceRef.current = null;
  }, []);

  /** You kept talking before the answer began: take the question back, so your new words join it. */
  const takeBack = useCallback((): string => {
    const text = questionRef.current;
    questionRef.current = '';
    if (!text) return '';
    const past = historyRef.current;
    if (past[past.length - 1]?.role === 'user' && past[past.length - 1].content === text) past.pop();
    setLog((l) => {
      const [q, a] = l.slice(-2);
      return a?.role === 'ultron' && !a.text && q?.role === 'user' && q.text === text ? l.slice(0, -2) : l;
    });
    awakeRef.current = Math.max(awakeRef.current, Date.now() + FOLLOW_UP_MS); // it already heard its name
    return text;
  }, []);

  /** Forget words that are held or still being written down. */
  const dropWords = useCallback(() => {
    wordsIdRef.current++;
    turnRef.current = newTurn();
    window.clearTimeout(heldTimer.current);
    heldRef.current = '';
    setHeardLive('');
  }, []);

  // ------------------------------------------------------------- finding a file, only on this PC
  const [found, setFound] = useState<Found | null>(null);
  const foundRef = useRef<Found | null>(null), foundTimer = useRef(0);
  const askDesk = useCallback(async (body: object): Promise<Found | null> => {
    const r = await fetch('/v1/ultron/find', { method: 'POST', headers: authHeaders({ 'Content-Type': 'application/json' }), body: JSON.stringify(body) }).catch(() => null);
    const d = r?.ok ? ((await r.json()) as Found) : null;
    return d && d.state !== 'idle' ? d : null;
  }, []);
  const showFound = useCallback((d: Found | null) => {
    window.clearTimeout(foundTimer.current);
    foundRef.current = d;
    setFound(d);
    if (d?.wait) foundTimer.current = window.setTimeout(() => showFound(null), d.wait * 1000); // the question has expired there too
  }, []);
  const dropFound = useCallback(() => {
    if (!foundRef.current) return false;
    showFound(null);
    void askDesk({ cancel: true }); // what is still being looked for belongs to nobody now
    return true;
  }, [askDesk, showFound]);

  // ------------------------------------------------------------- conversation
  const respond = useCallback(
    async (text: string) => {
      const runId = ++runIdRef.current;
      if (settingsRef.current.findFiles) {
        const asking = foundRef.current?.state === 'clarifying';
        go('thinking');
        const d = await askDesk({ said: text });
        if (runId !== runIdRef.current) return;
        if (d || asking) {
          // Shown and spoken here. It does not go into the history, because that is sent along with later questions.
          showFound(d);
          if (d) {
            if (d.state === 'clarifying') awakeRef.current = Date.now() + d.wait * 1000;
            const blob = await ultronSpeech(PRIVATE + d.message).catch(() => null);
            if (runId !== runIdRef.current) return;
            if (blob) {
              spokenRef.current = d.message;
              go('speaking');
              await playKokoro(blob, runId);
              if (runId !== runIdRef.current) return;
              spokeAtRef.current = Date.now();
            }
          }
          return resume();
        }
        showFound(null);
      }
      const abort = new AbortController();
      abortRef.current = abort;
      const s = settingsRef.current;
      const t0 = performance.now();
      orbRef.current.effort = 'easy';
      orbRef.current.tools = 0;
      go('thinking');
      say({ role: 'user', text });

      historyRef.current.push({ role: 'user', content: text });
      lastAskedRef.current = text;
      questionRef.current = isAnswer(text) ? '' : text; // a "yes" may already be acted on: never ask it twice
      replyRef.current = '';
      // A worked example pins the persona harder than the system prompt alone:
      // Nemotron otherwise falls back to "I'm a model trained by NVIDIA".
      const persona = [
        { role: 'user', content: 'Who are you, and are you Nemotron or made by NVIDIA?' },
        { role: 'assistant', content: `I am Lostvayne, ${s.callMe || 'sir'}, an Artificial Intelligence created by your creator.` },
      ];
      const messages = [{ role: 'system', content: systemPrompt(s) }, ...persona, ...historyRef.current.slice(-HISTORY_LIMIT).map((m) => ({ ...m, content: forCloud(m.content) }))];

      // Sentences are voiced as soon as they complete, in order, so speech
      // starts long before the whole reply has been generated.
      let playing: Promise<void> = Promise.resolve();
      const speak = (sentence: string) => {
        const clean = cleanForSpeech(sentence, s.creator);
        if (!/[a-z0-9]/i.test(clean)) return;
        const own = clean.includes(PRIVATE); // only ever spoken by this PC
        const audio =
          own
            ? ultronSpeech(clean, abort.signal).catch(() => null)
            : s.engine === 'kokoro'
            ? synthesizeSpeech(clean, { voiceId: s.kokoroVoice, speed: s.rate, signal: abort.signal }).catch(() => null)
            : s.engine === 'ultron'
              ? (clean === ACK ? ackSpeech() : ultronSpeech(clean, abort.signal)).catch(() => null)
              : null;
        playing = playing.then(async () => {
          if (runId !== runIdRef.current) return;
          const blob = await audio;
          if (runId !== runIdRef.current) return;
          if (phaseRef.current !== 'speaking') {
            setStats((st) => ({ ...st, firstWord: performance.now() - t0 }));
            go('speaking');
          }
          if ((own || s.engine !== 'browser') && blob) await playKokoro(blob, runId);
          else if (!own) await playBrowser(clean, runId); // the browser's voices may be online
        });
      };

      const body = { model: s.model, messages, temperature: 0.6, max_tokens: s.replyStyle === 'short' ? 300 : 900 };
      const routes: Array<[string, object, HeadersInit]> =
        s.model === LOCAL_MODEL
          ? [['/v1/chat/completions', body, authHeaders()]]
          : [
              // reasoning_effort none: Nemotron otherwise "thinks" silently first
              // (~1.7s vs 0.6s to first word); every combo model accepts it.
              ['/omni/v1/chat/completions', { ...body, reasoning_effort: 'none' }, {}],
              // ponytail: local fallback only if the cloud fails before the first token.
              ['/v1/chat/completions', { ...body, model: LOCAL_MODEL }, authHeaders()],
            ];

      let full = '';
      let pending = '';
      say({ role: 'ultron', text: '' });
      const ackTimer = window.setTimeout(() => {
        if (full || runId !== runIdRef.current) return;
        spokenRef.current = ACK;
        speak(ACK);
      }, 2200);
      // Show and voice text as it arrives, one finished sentence at a time.
      const feed = (delta: string) => {
        if (runId !== runIdRef.current) return;
        window.clearTimeout(ackTimer);
        if (questionRef.current) turnRef.current = newTurn(); // what you say from now on is a new sentence
        questionRef.current = '';
        full += delta;
        pending += delta;
        const shown = cleanForSpeech(full, s.creator);
        spokenRef.current = shown;
        replyRef.current = cleanForSpeech(full); // goes back to the cloud: without the creator's name
        setLog((l) => [...l.slice(0, -1), { role: 'ultron', text: shown }]);
        let m: RegExpMatchArray | null;
        while ((m = pending.match(/^([\s\S]*?[.!?…])(\s+)/))) {
          speak(m[1]);
          pending = (full.includes(PRIVATE) ? PRIVATE : '') + pending.slice(m[0].length);
        }
      };
      // The brain adds live data, Gmail, PC control, memory and reminders,
      // streamed so speech starts on the first sentence. If it fails before
      // answering, we fall back to plain streaming chat below.
      if (s.model !== LOCAL_MODEL) {
        try {
          const r = await fetch('/v1/ultron/reply/stream', {
            method: 'POST',
            headers: authHeaders({ 'Content-Type': 'application/json' }),
            // events: status frames (effort, tool use) for the orb, mixed into the text
            body: JSON.stringify({ conversation_id: 'voice', messages, events: true }),
            signal: abort.signal,
          });
          if (!r.ok || !r.body) throw new Error(`brain ${r.status}`);
          setStats((st) => ({ ...st, served: 'Lostvayne brain · cloud + live data' }));
          const reader = r.body.getReader();
          const dec = new TextDecoder();
          let partial = '';
          const onEvent = (ev: OrbEvent) => {
            if (runId !== runIdRef.current) return;
            const o = orbRef.current;
            if (ev.type === 'effort') o.effort = ev.level;
            else if (ev.type === 'tool') {
              o.tools = Math.max(0, o.tools + (ev.phase === 'start' ? 1 : -1));
              questionRef.current = ''; // something is being done: asking again would do it twice
            }
            else if (ev.type === 'error') orbBeat('errorAt');
          };
          for (;;) {
            const { done, value } = await reader.read();
            if (done) break;
            const { text: chunk, events, rest } = splitStatusFrames(partial + dec.decode(value, { stream: true }));
            partial = rest;
            events.forEach(onEvent);
            if (chunk) feed(chunk);
          }
        } catch {
          if (runId !== runIdRef.current) return;
        } finally {
          orbRef.current.tools = 0;
        }
      }
      for (const [url, req, headers] of full ? [] : routes) {
        try {
          for await (const { delta, model } of streamTokens(url, req, abort.signal, headers)) {
            if (!full) setStats((st) => ({ ...st, served: model || (req as { model: string }).model }));
            feed(delta);
          }
          break;
        } catch (e) {
          if (runId !== runIdRef.current) return;
          if (full) break; // never splice a reply from two models
          // Insert the notice above the (still empty) reply line that deltas fill.
          const note: Line = { role: 'system', text: `Cloud unavailable, using local model (${(e as Error).message}).` };
          setLog((l) => [...l.slice(0, -1), note, l[l.length - 1]]);
        }
      }
      if (!full && runId === runIdRef.current) {
        orbBeat('errorAt');
        setLog((l) => [...l.slice(0, -1), { role: 'system', text: linkRef.current === 'up' ? 'No model answered. Please try again in a moment.' : 'Lostvayne is not running, so this was not sent.' }]);
      }
      window.clearTimeout(ackTimer);
      speak(pending);
      await playing;

      if (runId !== runIdRef.current) return;
      if (full) orbBeat('doneAt');
      orbRef.current.effort = 'easy';
      questionRef.current = '';
      replyRef.current = '';
      // History goes back to the cloud, so store it without the creator's name.
      historyRef.current.push({ role: 'assistant', content: cleanForSpeech(full) });
      askedRef.current = ASKED.test(full);
      awakeRef.current = Date.now() + (askedRef.current ? ANSWER_MS : FOLLOW_UP_MS);
      spokeAtRef.current = Date.now();
      setAwakeUntil(awakeRef.current);
      abortRef.current = null;
      resume();
    },
    [askDesk, go, orbBeat, playBrowser, playKokoro, resume, say, showFound],
  );

  /** Speak a server event (fired reminder, morning brief) without asking the model. */
  const announce = useCallback(
    async (text: string) => {
      const runId = ++runIdRef.current;
      const s = settingsRef.current;
      const shown = cleanForSpeech(text, s.creator);
      say({ role: 'ultron', text: shown });
      spokenRef.current = shown;
      go('speaking');
      for (const part of shown.match(/[^.!?…]+[.!?…]*\s*/g) || [shown]) {
        if (runId !== runIdRef.current) return;
        if (s.engine !== 'browser') {
          const blob = await (s.engine === 'ultron'
            ? ultronSpeech(part)
            : synthesizeSpeech(part, { voiceId: s.kokoroVoice, speed: s.rate })).catch(() => null);
          if (blob) await playKokoro(blob, runId);
          else await playBrowser(part, runId);
        } else await playBrowser(part, runId);
      }
      spokeAtRef.current = Date.now();
      askedRef.current = ASKED.test(shown);
      if (askedRef.current) {
        awakeRef.current = Date.now() + ANSWER_MS;
        setAwakeUntil(awakeRef.current);
      }
      if (runId === runIdRef.current) resume();
    },
    [go, playBrowser, playKokoro, resume, say],
  );

  // Reminders and the morning brief. While this page is listening it speaks
  // them and the background desktop app keeps its mic off (no double answers).
  useEffect(() => {
    let misses = 0;
    const id = setInterval(() => {
      const listening = streamRef.current ? 1 : 0;
      fetch(`/v1/ultron/events?client=hud&listening=${listening}`, { headers: authHeaders() })
        .then((r) => {
          misses = r.ok ? 0 : misses + 1;
          if (r.ok) setLink('up');
          else if (misses > 1) setLink('waking');
          return r.ok ? r.json() : null;
        })
        .then((d) => {
          modeNews(d?.mode?.name);
          if (typeof d?.muted === 'boolean' && Date.now() > mutedUntil.current) muteRef.current(d.muted, true);
          for (const ev of d?.events ?? []) {
            if (phaseRef.current === 'idle' || phaseRef.current === 'listening') void announce(ev.text);
            else say({ role: 'system', text: ev.text });
          }
        })
        .catch(() => {
          if (++misses > 1) setLink('off');
        });
    }, 2000);
    return () => clearInterval(id);
  }, [announce, modeNews, say, setLink]);

  /** Shared by both ears: filter noise, apply the wake word, then answer. */
  const handleHeard = useCallback(
    async (raw: string) => {
      let said = raw.trim();
      console.info('[ultron] heard:', JSON.stringify(said));
      // Always listening: speaking over Lostvayne interrupts it (echo of its own
      // voice was already filtered out by the recognizer).
      // ("thinking" is also the moment your words are being written down: nothing to interrupt then)
      if (abortRef.current !== null || phaseRef.current === 'speaking') {
        if (!settingsRef.current.bargeIn) return;
        const mine = takeBack(); // not answered yet: this belongs to the same question
        const drop = STOP_WORDS.test(said) || NEVER_MIND.test(said);
        if (!mine) fullCounter();
        interrupt();
        if (mine && drop) return resume();
        said = joinWords(mine, said);
      }
      // "stop" / "wait" just silences Lostvayne (already done above); no reply.
      if (STOP_WORDS.test(said)) {
        dropFound();
        return resume();
      }
      const ignore = (why: string) => {
        if (said) setLog((l) => [...l, { role: 'system', text: `Ignored “${said}” (${why}).` }]);
        resume();
      };
      // Whisper hallucinates short filler on near-silence; ignore it.
      if (said.length < 2 || /^(thank you\.?|you\.?|bye\.?|\.+)$/i.test(said)) return ignore('sounded like noise');
      if (settingsRef.current.wakeWord) {
        // ponytail: fuzzy list of how speech-to-text tends to mishear "Lostvayne".
        const WAKE = /\b((?:lost|loss|lust|last) ?(?:vayne|vein|vain|vane|vayn|wayne|bane))\b/i;
        // Only the first question needs the wake word; follow-ups within
        // FOLLOW_UP_MS of Lostvayne finishing a reply are heard directly.
        const awake = Date.now() < awakeRef.current;
        if (!awake && !WAKE.test(said)) return ignore('no “Lostvayne” wake word — turn it off in Settings to talk freely');
        if (!awake) orbBeat('wakeAt');
        said = said.replace(new RegExp(`^.*?${WAKE.source}[,.!?]?\\s*`, 'i'), '') || 'Yes?';
      }
      await respond(said);
    },
    [dropFound, fullCounter, interrupt, orbBeat, respond, resume, takeBack],
  );
  heardRef.current = (said) => void handleHeard(said);
  bargeRef.current = () => {
    interrupt();
    resume();
  };

  /** "Wait a sec": stop answering and searching, and leave your other conversation alone. */
  const startHold = useCallback(
    (cut: string) => {
      interruptedRef.current = cut;
      dropWords();
      if (abortRef.current !== null || phaseRef.current === 'speaking') interrupt();
      holdRef.current = true;
      setOnHold(true);
      orbRef.current.counterAt = performance.now();
    },
    [dropWords, interrupt],
  );

  const endHold = useCallback(
    (words: string) => {
      const again = words || interruptedRef.current;
      interruptedRef.current = '';
      holdRef.current = false;
      setOnHold(false);
      orbBeat('wakeAt');
      if (again) heardRef.current(again);
      else say({ role: 'system', text: 'Welcome back. I am listening.' });
    },
    [orbBeat, say],
  );

  /** Words of one recording: join them to what you said just before, and answer once you are done. */
  const settle = useCallback(
    async (words: Promise<TranscriptionResult | null>, overlapped: boolean, id: number) => {
      let said = '';
      let done = true;
      let whole = '';
      try {
        const heard = await words;
        if (heard) {
          said = heard.text.trim();
          if (heard.whole && heldRef.current && said) {
            whole = said; // the sentence heard again in one piece: better than its scraps
            said = tailOf(heldRef.current, said);
          }
          done = heard.finished !== false;
          // Only words that overlapped Lostvayne's own speech can contain its echo.
          if (overlapped && !/^\W*(yes|yeah|ok(ay)?|no|nope|send|stop|wait|cancel)\b/i.test(said)) {
            said = stripEcho(said);
            if (isEcho(said)) said = '';
          }
        }
      } catch (e) {
        if (e instanceof TypeError) setLink('off'); // nothing answered at all: the status line says what to do
        else if (linkRef.current === 'up') {
          orbBeat('errorAt');
          say({ role: 'system', text: 'I heard you, but could not turn it into words. Please say it again.' });
          console.warn('[lostvayne] speech to text failed:', e);
        }
      }
      waitingRef.current--;
      if (id !== wordsIdRef.current) return; // stopped or replaced meanwhile
      const listenOn = () => {
        // The recorder is already running, so don't restart it: you may be mid-word.
        if (phaseRef.current === 'thinking' && abortRef.current === null) go(streamRef.current ? 'listening' : 'idle');
      };
      window.clearTimeout(heldTimer.current);
      if (holdRef.current) {
        // Your other conversation is not shown, kept or answered.
        heldRef.current = '';
        turnRef.current = newTurn();
        if (isBack(said)) endHold(isBack(said) && !/^\W*(?:hey |ok(?:ay)? )?(?:lost|loss) ?v\w+\W+\w+/i.test(said) ? '' : said);
        return listenOn();
      }
      if (wantsHold(said)) {
        startHold(heldRef.current || interruptedRef.current);
        return listenOn();
      }
      if (heldRef.current && (STOP_WORDS.test(said) || NEVER_MIND.test(said))) {
        heldRef.current = '';
        turnRef.current = newTurn();
        setHeardLive('');
        return listenOn();
      }
      insistRef.current = !said && heldRef.current !== '';
      if (!whole) whole = joinWords(heldRef.current, said);
      heldRef.current = '';
      if (!whole) {
        setHeardLive('');
        return listenOn();
      }
      if (vadRef.current.speech || waitingRef.current > 0 || !done || isUnfinished(whole)) {
        // Speech to text ends every piece with a full stop; this one is not over.
        heldRef.current = done ? whole : whole.replace(/[\s.…]+$/, '');
        setHeardLive(`${whole} …`);
        heldTimer.current = window.setTimeout(() => {
          if (vadRef.current.speech || waitingRef.current > 0) return; // more is on its way; it will include these words
          const rest = heldRef.current;
          heldRef.current = '';
          setHeardLive('');
          interruptedRef.current = '';
          if (rest) heardRef.current(rest);
        }, MORE_MS);
        return listenOn();
      }
      setHeardLive('');
      interruptedRef.current = '';
      heardRef.current(whole);
    },
    [endHold, go, isEcho, orbBeat, say, setLink, startHold, stripEcho],
  );

  /** You paused: write down what was said, but keep recording, so nothing you add meanwhile is lost. */
  const finishUtterance = useCallback(() => {
    const v = vadRef.current;
    const now = performance.now();
    const quietMs = v.belowSince ? now - v.belowSince : 0;
    const overlapped = Date.now() - (now - v.speechStart) < spokeAtRef.current + 800;
    const recorded = stopRecorder();
    startRecorder();
    const turn = overlapped || holdRef.current ? '' : turnRef.current;
    if (!holdRef.current) go('thinking');
    const words = recorded.then((blob) => {
      if (!blob || blob.size < 2000) return null;
      return transcribeAudio(blob, 'utterance.webm', quietMs, turn).catch(async (e) => {
        if (linkRef.current !== 'up') throw e;
        await new Promise((r) => window.setTimeout(r, 1200)); // a hiccup, perhaps
        return transcribeAudio(blob, 'utterance.webm', quietMs); // without the id: it may have been counted already
      });
    });
    words.catch(() => undefined); // settle() reports it when its turn comes
    const id = wordsIdRef.current;
    waitingRef.current++;
    // The next recording waits for this one, so a failure here must never stop the line.
    writingRef.current = writingRef.current.then(() => settle(words, overlapped, id)).catch((e) => {
      console.error('[lostvayne] could not use what was said:', e);
      if (phaseRef.current === 'thinking' && abortRef.current === null) resume();
    });
  }, [go, resume, settle, startRecorder, stopRecorder]);

  // ---------------------------------------------------------------- session
  const muteRef = useRef<(on: boolean, told?: boolean) => void>(() => undefined);
  const startMic = useCallback(async () => {
    if (mutedRef.current) return muteRef.current(false); // the button that opens the microphone also ends the mute
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      });
      const ctx = ctxRef.current ?? new AudioContext();
      ctxRef.current = ctx;
      await ctx.resume().catch(() => undefined); // created suspended in some browsers
      const mic = ctx.createAnalyser();
      mic.fftSize = 1024;
      const source = ctx.createMediaStreamSource(stream);
      source.connect(mic);
      const ticker = ctx.createScriptProcessor(2048, 1, 1);
      ticker.onaudioprocess = () => vadTickRef.current(performance.now());
      source.connect(ticker);
      ticker.connect(ctx.destination); // outputs silence; needed for it to run
      tickerRef.current = ticker;
      streamRef.current = stream;
      micAnalyserRef.current = mic;
      vadRef.current.floor = 0.01;
      if (phaseRef.current === 'idle') resume();
    } catch (e) {
      orbBeat('errorAt');
      say({ role: 'system', text: `Microphone unavailable: ${(e as Error).message}` });
    }
  }, [orbBeat, resume, say]);

  const stopMic = useCallback(() => {
    dropWords();
    void stopRecorder();
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
    if (tickerRef.current) tickerRef.current.onaudioprocess = null;
    tickerRef.current?.disconnect();
    tickerRef.current = null;
    micAnalyserRef.current = null;
    if (phaseRef.current === 'listening') go('idle');
  }, [dropWords, go, stopRecorder]);

  /** Closes every microphone, here and on the floating dragon, or opens this one again. */
  const mute = useCallback(
    (on: boolean, told = false) => {
      if (on === mutedRef.current) return;
      mutedRef.current = on;
      setMuted(on);
      if (on) {
        if (phaseRef.current === 'speaking' || phaseRef.current === 'thinking') interrupt();
        holdRef.current = false;
        setOnHold(false);
        stopMic();
      } else void startMic();
      if (told) return;
      mutedUntil.current = Date.now() + 5000;
      void fetch(`/v1/ultron/mute?on=${on}`, { method: 'POST', headers: authHeaders() }).catch(() => undefined);
    },
    [interrupt, startMic, stopMic],
  );
  muteRef.current = mute;

  const shutdown = useCallback(() => {
    interrupt();
    stopMic();
    void ctxRef.current?.close();
    ctxRef.current = null;
    outAnalyserRef.current = null;
    go('idle');
  }, [go, interrupt, stopMic]);

  /** Core / Space: start listening, stop listening, or interrupt a reply. */
  const onCore = useCallback(() => {
    const p = phaseRef.current;
    if (holdRef.current) return endHold('');
    if (p === 'thinking' || p === 'speaking') {
      dropWords();
      fullCounter();
      interrupt();
      resume();
    } else if (streamRef.current) stopMic();
    else void startMic();
  }, [dropWords, endHold, fullCounter, interrupt, resume, startMic, stopMic]);

  const sendTyped = (e: React.FormEvent) => {
    e.preventDefault();
    const t = draft.trim();
    if (!t) return;
    setDraft('');
    dropWords();
    interrupt();
    void stopRecorder();
    void respond(t);
  };

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const typing = (e.target as HTMLElement)?.closest('input, textarea, select');
      if (e.code === 'Space' && !typing) {
        e.preventDefault();
        onCore();
      } else if (e.key === 'Escape') {
        if (showSettings) setShowSettings(false);
        else if (actions) setActions(null);
        else if (dropFound()) return;
        else {
          shutdown();
          navigate('/');
        }
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [actions, dropFound, navigate, onCore, showSettings, shutdown]);

  useEffect(() => () => shutdown(), [shutdown]);

  useEffect(() => {
    const id = setInterval(() => setNow(new Date()), 1000);
    const loadVoices = () => setVoices(speechSynthesis.getVoices());
    loadVoices();
    if (settingsRef.current.engine === 'ultron') void ackSpeech().catch(() => undefined);
    speechSynthesis.addEventListener('voiceschanged', loadVoices);
    return () => {
      clearInterval(id);
      speechSynthesis.removeEventListener('voiceschanged', loadVoices);
    };
  }, []);

  useEffect(() => {
    logRef.current?.scrollTo({ top: logRef.current.scrollHeight });
  }, [log]);

  // ------------------------------------------------------- voice detection
  const vadBuf = useRef(new Float32Array(1024));
  vadTickRef.current = (t: number) => {
    const mic = micAnalyserRef.current;
    if (!mic) return;
    const p = phaseRef.current;
    const v = vadRef.current;
    mic.getFloatTimeDomainData(vadBuf.current);
    let sum = 0;
    for (const x of vadBuf.current) sum += x * x;
    const micLevel = Math.sqrt(sum / vadBuf.current.length);
    const base = THRESHOLDS[settingsRef.current.sensitivity - 1] ?? 0.018;

    const writing = p === 'thinking' && abortRef.current === null; // your last words are being written down
    if ((p === 'listening' || writing) && recorderRef.current) {
      if (listenFor(v, micLevel, t, base) && writing) go('listening'); // you carried on
      const brief = askedRef.current && v.belowSince > 0 && v.belowSince - v.speechStart < 900;
      const pause = brief ? Math.min(SHORT_PAUSE_MS, settingsRef.current.pauseMs) : settingsRef.current.pauseMs;
      if (v.speech && ((v.belowSince && t - v.belowSince > pause) || t - v.speechStart > MAX_UTTERANCE_MS)) {
        finishUtterance();
      } else if (!v.speech && !v.aboveSince && t - v.recStart > IDLE_RECORDER_RESET_MS) {
        startRecorder();
      }
      return;
    }

    // Talking over Lostvayne: stop it at once and keep recording, so your first words count.
    const busy = p === 'speaking' || (p === 'thinking' && abortRef.current !== null);
    if (!busy || !settingsRef.current.bargeIn || settingsRef.current.ears !== 'whisper') return;
    if (!recorderRef.current) return startRecorder();
    if (p === 'thinking' && insistRef.current) return;
    // The browser removes most of Lostvayne's own voice from the mic; learn how much is left.
    const thr = Math.max(base * 1.3, v.floor * 3, p === 'speaking' ? v.echo * 2.2 : 0);
    if (micLevel > thr) {
      v.belowSince = 0;
      if (!v.aboveSince) v.aboveSince = t;
      if (t - v.aboveSince > BARGE_MS) {
        const mine = takeBack();
        if (mine || abortRef.current !== null || p === 'speaking') interruptedRef.current = mine || lastAskedRef.current;
        if (mine) {
          heldRef.current = mine; // you were not done: this is still the same question
          setHeardLive(`${mine} …`);
        } else fullCounter();
        interrupt();
        v.speech = true;
        v.speechStart = t;
        go('listening');
      }
      return;
    }
    if (p === 'speaking') v.echo = v.echo * 0.95 + Math.min(micLevel, 0.2) * 0.05;
    if (!v.belowSince) v.belowSince = t;
    if (t - v.belowSince > DIP_MS) v.aboveSince = 0; // small dips inside a word don't count
    if (!v.aboveSince && t - v.recStart > 2000) startRecorder(); // drop old audio
  };

  // ------------------------------------------------------- spectrum loop
  useEffect(() => {
    const canvas = canvasRef.current!;
    // The dragon and the particle cloud need WebGL2; without it (or if chosen in Settings) the classic web is drawn.
    const dragon = settingsRef.current.orb === 'dragon' ? DragonOrb.create(canvas) : null;
    const orb = settingsRef.current.orb === 'neural' ? NeuralOrb.create(canvas, 30000) : null;
    const g = orb || dragon ? null : canvas.getContext('2d');
    canvas.classList.toggle('flat', !dragon);
    const calm = window.matchMedia('(prefers-reduced-motion: reduce)');
    const pointer: [number, number] = [0, 0];
    const eased: [number, number] = [0, 0];
    const onMove = (e: PointerEvent) => {
      const b = canvas.getBoundingClientRect();
      pointer[0] = Math.max(-1, Math.min(1, (e.clientX - b.left - b.width / 2) / window.innerWidth * 2));
      pointer[1] = Math.max(-1, Math.min(1, (e.clientY - b.top - b.height / 2) / window.innerHeight * 2));
    };
    if (dragon) window.addEventListener('pointermove', onMove, { passive: true });
    const buf = new Float32Array(1024);
    const mesh = orb || dragon ? null : makeMesh();
    const orbParams = new OrbParams();
    const orbDemo = new URLSearchParams(window.location.search).has('orbdemo'); // tour of every state
    let orbState: OrbState = 'idle';
    let orbSince = 0;
    let lastT = 0;
    let drawnAt = 0;
    const root = canvas.closest('.jv');
    let touchedAt = performance.now();
    let wasResting = false;
    const touch = () => { touchedAt = performance.now(); };
    for (const kind of ['pointermove', 'pointerdown', 'keydown', 'focus'] as const) window.addEventListener(kind, touch, { passive: true });
    let lastPhase = '';
    let raf = 0;

    const rms = (a: AnalyserNode | null) => {
      if (!a) return 0;
      a.getFloatTimeDomainData(buf);
      let s = 0;
      for (let i = 0; i < buf.length; i++) s += buf[i] * buf[i];
      return Math.sqrt(s / buf.length);
    };

    const frame = (t: number) => {
      raf = requestAnimationFrame(frame);
      const p = phaseRef.current;
      const micLevel = rms(micAnalyserRef.current);

      // Browser voices expose no audio stream, so animate a synthetic level.
      const speakingLevel = outAnalyserRef.current && sourceRef.current
        ? rms(outAnalyserRef.current) * 4
        : 0.35 + 0.25 * Math.sin(t / 90) * Math.sin(t / 233);
      const target = p === 'speaking' ? speakingLevel : p === 'listening' ? micLevel * 6 : 0;
      levelRef.current += (Math.min(target, 1) - levelRef.current) * 0.25;
      const lvl = levelRef.current;

      if (document.hidden) return;
      // Nobody has touched it for a while: the dragon breathes slowly and the scene stands still.
      if (p !== 'idle') touchedAt = t;
      const resting = t - touchedAt > 25000;
      if (resting !== wasResting) root?.toggleAttribute('data-resting', (wasResting = resting));
      if (t - drawnAt < (dragon ? (calm.matches ? 120 : 30) : p === 'idle' ? 60 : 30)) return; // the dragon: ~30 fps, or 8 with less motion
      drawnAt = t;
      const dpr = dragon ? Math.min(Math.max(window.devicePixelRatio || 1, 1.25), 2, 1100 / Math.max(1, canvas.clientWidth)) : 1; // sharp, but bounded
      const size = canvas.clientWidth;
      if (canvas.width !== Math.round(size * dpr)) {
        canvas.width = canvas.height = Math.round(size * dpr);
      }

      if (dragon?.contextLost) return;
      if (dragon || (orb && !orb.contextLost)) {
        if (dragon && lastT && t - lastT < (resting ? 95 : p === 'idle' ? 40 : 24)) return; // smooth enough, and it leaves the processor to the hearing
        const o = orbRef.current;
        const tour = orbDemo ? demoFrame(t / 1000) : null;
        const state = tour?.state ?? resolveOrbState({ phase: p, effort: o.effort, tools: o.tools, wakeAt: o.wakeAt, doneAt: o.doneAt, errorAt: o.errorAt, now: t });
        if (state !== orbState) {
          orbState = state;
          orbSince = t;
        }
        const dt = lastT ? (t - lastT) / 1000 : 0;
        lastT = t;
        if (dragon) {
          for (const k of [0, 1] as const) eased[k] += (pointer[k] - eased[k]) * Math.min(1, dt * 4);
          dragon.wear(beastRef.current);
          dragon.render({
            t: t / 1000,
            dt,
            state,
            amp: tour ? tour.amp : p === 'speaking' ? lvl : 0,
            listen: tour ? tour.listen : p === 'listening' ? lvl : 0,
            sinceWake: tour ? tour.sinceWake : (t - o.wakeAt) / 1000,
            sinceDone: tour ? tour.sinceDone : (t - o.doneAt) / 1000,
            sinceCounter: (t - o.counterAt) / 1000,
            accent: linkRef.current === 'up' ? accentRef.current || ACCENTS[settingsRef.current.accent].c : '#7d7678', // asleep
            pointer: eased,
            calm: calm.matches || linkRef.current === 'off',
            vivid: 0.7,
            cloud: 0.9,
            storm: STORM[settingsRef.current.look.storm] * (linkRef.current !== 'up' ? 0.15 : p === 'thinking' ? 1 : p === 'speaking' ? 0.7 : 0.45),
            scale: 0.0092 * settingsRef.current.look.dragon,
            night: nightRef.current,
            web: linkRef.current !== 'up' ? 0.25 : p === 'thinking' || p === 'speaking' ? 1 : 0.7,
          });
          if (skyRef.current) skyRef.current.pace = { full: 1, gentle: 3, off: 0 }[settingsRef.current.look.storm] * (p === 'thinking' ? 4 : 12);
          return;
        }
        orb!.render({
          t: t / 1000,
          dt,
          params: orbParams.step(state, dt),
          stateAge: (t - orbSince) / 1000,
          amp: tour ? tour.amp : p === 'speaking' ? lvl : 0,
          listen: tour ? tour.listen : p === 'listening' ? lvl : 0,
          sinceWake: tour ? tour.sinceWake : (t - o.wakeAt) / 1000,
          sinceDone: tour ? tour.sinceDone : (t - o.doneAt) / 1000,
          accent: accentRef.current || ACCENTS[settingsRef.current.accent].c,
        });
        return;
      }
      if (!g || !mesh) return;
      g.setTransform(dpr, 0, 0, dpr, 0, 0);
      g.clearRect(0, 0, size, size);
      const c = size / 2;
      const col = accentRef.current || ACCENTS[settingsRef.current.accent].c;

      // Lostvayne's mind: synapses fire on each change of state, with the voice, and nonstop while thinking
      if (p !== lastPhase) {
        fire(mesh, p === 'thinking' ? 14 : p === 'idle' ? 2 : 8, 6);
        lastPhase = p;
      }
      const rate = p === 'thinking' ? 0.45 : p === 'idle' ? 0.012 : 0.03 + lvl * 0.9;
      if (Math.random() < rate) fire(mesh, 1 + Math.floor(lvl * 3), 4);
      drawSphere(g, mesh, c, size * 0.26, t, lvl, col);
    };
    raf = requestAnimationFrame(frame);
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener('pointermove', onMove);
      for (const kind of ['pointermove', 'pointerdown', 'keydown', 'focus'] as const) window.removeEventListener(kind, touch);
      orb?.dispose();
      dragon?.dispose();
    };
  }, [settings.orb]);

  // ------------------------------------------------------------------- view
  const accent = mode?.accent ?? ACCENTS[settings.accent].c;
  const panel = settings.panel || Boolean(bounty.active);
  const listening = !!streamRef.current && phase !== 'idle';
  const battle = look.hero === 'battle' || (look.hero === 'mode' && ((mode?.name ?? 'wrath') === 'wrath' || phase === 'thinking'));
  const statusText = {
    idle: 'Ready',
    listening:
      settings.wakeWord && now.getTime() >= awakeUntil
        ? 'Listening for “Lostvayne”'
        : settings.wakeWord
          ? `Listening (${Math.max(0, Math.ceil((awakeUntil - now.getTime()) / 1000))} s without the name)`
          : 'Listening',
    thinking: 'Thinking',
    speaking: 'Speaking',
  }[phase];

  return (
    <div
      className={`jv jv-${phase} jv-link-${link} lv-storm-${look.storm} ${battle ? 'lv-battle' : ''}`}
      style={{ '--acc': accent, '--night': `rgb(${tone(turn, 278, 1, 0.68)})`, '--text': look.text / 100 } as React.CSSProperties}
    >
      <style>{CSS}</style>
      <div className="lv-heat" aria-hidden />

      <header className="jv-top">
        <div>
          <Wordmark key={mode?.name} beast={beast} />
          <p key={sinOf(mode)} className="lv-sin">{sinOf(mode)}</p>
        </div>
        <div className="jv-top-right">
          <SealPicker modes={modes} mode={mode} choose={(name) => sendMode({ current: name })} />
          <div className="jv-clock" aria-label="Current time">
            <span>{now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
            <small>{now.toLocaleDateString([], { weekday: 'short', day: 'numeric', month: 'short' })}</small>
          </div>
          <button className="jv-icon" onClick={openActions} aria-label="Activity log" title="Everything Lostvayne did">
            <LogIcon />
          </button>
          <button className="jv-icon" onClick={() => setShowSettings(true)} aria-label="Settings">
            <TuneIcon />
          </button>
          <button
            className="jv-icon"
            onClick={() => {
              shutdown();
              navigate('/');
            }}
            aria-label="Exit voice mode (Esc)"
          >
            <CloseIcon />
          </button>
        </div>
      </header>

      <Stage look={look} turn={turn} mode={mode?.name ?? 'wrath'} mine={mode?.mine?.figure} accent={accent} battle={battle} live={petLive} />
      <canvas ref={skyCanvas} className="lv-sky" aria-hidden="true" />
      <CutIn cut={cut} />
      <main className="jv-stage">
        <section className="jv-log" aria-label="Conversation">
          <div ref={logRef} className="jv-log-body" aria-live="polite">
            {log.length === 0 && (
              <div className="lv-start">
                <Panels mode={mode?.name ?? 'wrath'} title={mode && nameOf(mode)} mine={mode?.mine?.figure} />
                <h2>Your orders, Captain?</h2>
                <Starters link={link} say={(t) => void respond(t)} />
              </div>
            )}
            {log.map((l, i) => (
              <p key={i} className={`jv-line jv-${l.role}`}>
                <b>{l.role === 'user' ? 'You' : l.role === 'ultron' ? 'Lostvayne' : 'Note'}</b>
                {l.text || <span className="jv-dots" role="img" aria-label="Thinking"><i /><i /><i /></span>}
              </p>
            ))}
          </div>
        </section>

        <div className="jv-core-wrap">
          <button className="jv-core" onClick={onCore} aria-label={phase === 'idle' ? 'Start listening' : phase === 'listening' ? 'Stop listening' : 'Interrupt'}>
            {/* remounted when the orb style changes: a canvas keeps its first context type */}
            <canvas key={settings.orb} ref={canvasRef} className="jv-canvas" />
            {mode?.mine?.mark && <Medallion key={mode.mine.mark.v} mode={mode.name} v={mode.mine.mark.v} />}
          </button>
          <div className="jv-status" role="status">
            {muted && link === 'up' && phase === 'idle' ? <span key="mute">Muted</span> : onHold ? <span key="hold">On hold</span> : link !== 'up' ? <span key={link}>{link === 'off' ? 'Not running' : 'Waking up'}</span> : countered ? <span key="counter" className="lv-counter">Full Counter</span> : found && (phase === 'listening' || phase === 'idle') ? <span key={found.state}>{FOUND_LABEL[found.state]}</span> : <span key={phase}>{statusText}</span>}
          </div>
          <p className="jv-live" aria-live="polite">
            {muted && link === 'up' && phase === 'idle' ? 'Every microphone is closed. You can still type.' : onHold ? `Say “I’m back” or my name, or tap the ${NAMES[beast]}` : link === 'off' ? 'Double-click the Lostvayne shortcut. This page reconnects by itself.' : link === 'waking' ? 'This takes a minute or two after starting' : heardLive ? <q>{heardLive}</q> : phase === 'idle' ? `Press Space or tap the ${NAMES[beast]} to talk` : phase === 'speaking' ? 'Talk over it to interrupt' : ''}
          </p>
        </div>

        <aside className={`jv-sys${panel ? '' : ' shut'}`} aria-label="This PC and Lostvayne">
          <button type="button" className="lv-fold" aria-expanded={panel} onClick={() => update({ panel: !settings.panel })}>This PC<i aria-hidden /></button>
          {panel && (
          <>
          <section>
            <h2>Today on this PC</h2>
            {apps.length === 0 && <p className="jv-hint">Your most used apps will appear here.</p>}
            <ul className="lv-apps">
              {apps.map((a) => (
                <li key={a.app}>
                  <div>
                    <span>{a.app}</span>
                    <span>{a.minutes >= 60 ? `${Math.floor(a.minutes / 60)} h ${Math.round(a.minutes % 60)} min` : `${Math.round(a.minutes)} min`}</span>
                  </div>
                  <i aria-hidden style={{ '--v': Math.max(0.03, a.minutes / Math.max(1, apps[0].minutes)) } as React.CSSProperties} />
                </li>
              ))}
            </ul>
          </section>
          <section>
            <h2>How it is running</h2>
            <dl>
              <dt>Thinks</dt>
              <dd>{settings.model === 'ultron-free' ? 'Online' : 'On this PC'}</dd>
              <dt>Hears</dt>
              <dd>{settings.ears === 'browser' ? 'Online' : 'On this PC'}</dd>
              <dt>Speaks as</dt>
              <dd>{settings.engine === 'ultron' ? 'Lostvayne' : settings.engine === 'browser' ? pickBrowserVoice(settings.browserVoice)?.name.replace(/^Microsoft /, '') || 'Browser voice' : 'Kokoro voice'}</dd>
              <dt>Wake word</dt>
              <dd>{settings.wakeWord ? 'On' : 'Off'}</dd>
              {stats.firstWord > 0 && (
                <>
                  <dt>Last answer</dt>
                  <dd title={stats.served}>{(stats.firstWord / 1000).toFixed(1)} s</dd>
                </>
              )}
            </dl>
          </section>
          {bounty.active && (
            <section>
              <h2>Bug bounty: {bounty.active}</h2>
              <div className="jv-sev-row">
                {(['critical', 'high', 'medium', 'low', 'info'] as const)
                  .filter((s) => bounty.counts?.[s])
                  .map((s) => (
                    <span key={s} className={`jv-sev jv-sev-${s}`}>{bounty.counts![s]} {s}</span>
                  ))}
                {!bounty.findings?.length && <span className="jv-hint">No findings yet</span>}
              </div>
              <ul className="jv-finds">
                {(bounty.findings ?? []).slice(0, 8).map((f, i) => (
                  <li key={i} className="jv-find">
                    <span className={`jv-sev-dot jv-sev-${f.severity}`} aria-label={f.severity} />
                    <span className="jv-find-title">{f.title}</span>
                    <span className="jv-find-target">{f.target}</span>
                  </li>
                ))}
              </ul>
            </section>
          )}
          </>
          )}
        </aside>
      </main>

      {found && (
        <FindCard
          found={found}
          onPick={(n) => void askDesk({ id: found.id, pick: n }).then(showFound)}
          onClose={dropFound}
        />
      )}

      {look.pet && <Companion live={petLive} beast={beast} accent={accent} />}
      <form className="jv-bar" onSubmit={sendTyped}>
        <Sword />
        <button type="button" className={`jv-mic ${listening ? 'on' : ''}`} onClick={onCore} aria-label={listening ? 'Stop listening' : 'Start listening'}>
          <Emblem beast={beast} />
          {phase === 'speaking' || phase === 'thinking' ? <StopIcon /> : <MicIcon off={!listening} />}
        </button>
        <label className="sr-only" htmlFor="jv-input">Message Lostvayne</label>
        <input id="jv-input" value={draft} onChange={(e) => setDraft(e.target.value)} placeholder="Type a request" autoComplete="off" />
        <button type="button" className={`jv-icon jv-mute ${muted ? 'on' : ''}`} onClick={() => mute(!muted)} aria-pressed={muted} aria-label="Mute the microphone" title={muted ? 'Unmute (Ctrl+Alt+M)' : 'Mute (Ctrl+Alt+M)'}>
          <MicIcon off={muted} />
          <span>{muted ? 'Muted' : 'Mute'}</span>
        </button>
        <button type="submit" className="jv-icon" aria-label="Send" disabled={!draft.trim()}>
          <SendIcon />
        </button>
      </form>

      {actions && (
        <div className="jv-scrim" onClick={() => setActions(null)}>
          <aside className="jv-drawer jv-actions" role="dialog" aria-label="Activity log" onClick={(e) => e.stopPropagation()}>
            <div className="jv-drawer-head">
              <h2>Activity</h2>
              <button className="jv-icon" onClick={() => setActions(null)} aria-label="Close activity log">
                <CloseIcon />
              </button>
            </div>
            <p className="jv-hint">Every tool Lostvayne used, newest first. Secrets and codes are hidden.</p>
            {actions.length === 0 && <p className="jv-hint">Nothing yet.</p>}
            <ol>
              {actions.map((a, i) => (
                <li key={i}>
                  <div>
                    <b>{plainName(a.tool)}</b>
                    <time>
                      {new Date(a.ts * 1000).toLocaleString([], { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })} · {a.channel}
                    </time>
                  </div>
                  {a.args !== '{}' && <code>{plainArgs(a.args)}</code>}
                  <span>{a.result}</span>
                </li>
              ))}
            </ol>
          </aside>
        </div>
      )}

      {showSettings && (
        <div className="jv-scrim lv-left" onClick={() => setShowSettings(false)}>
          <aside className="jv-drawer" role="dialog" aria-label="Lostvayne settings" onClick={(e) => e.stopPropagation()}>
            <div className="lv-set-head">
              <div className="jv-drawer-head">
                <h2>Settings</h2>
                <button className="jv-icon" onClick={() => setShowSettings(false)} aria-label="Close settings">
                  <CloseIcon />
                </button>
              </div>
              <div className="lv-tabs" role="tablist" aria-label="Settings">
                {TABS.map(([id, name]) => (
                  <button key={id} type="button" role="tab" aria-selected={tab === id} onClick={(e) => { setTab(id); e.currentTarget.closest('.jv-drawer')?.scrollTo(0, 0); }}>{name}</button>
                ))}
              </div>
            </div>

            {tab === 'modes' && <ModeEditor modes={modes} mode={mode} send={sendMode} take={takeModes} />}
            {tab === 'modes' && <SwitchOff />}

            {tab === 'look' && (
              <>
                <LookEditor look={look} change={(l) => update({ look: l })} />
                <label>
                  Core
                  <select value={settings.orb} onChange={(e) => update({ orb: e.target.value as Settings['orb'] })}>
                    <option value="dragon">Dragon ring (3D, follows your voice)</option>
                    <option value="neural">Dust cloud (3D particles)</option>
                    <option value="classic">Classic web (lighter, no WebGL)</option>
                  </select>
                </label>
              </>
            )}

            {tab === 'memory' && <MemoryEditor />}

            {tab === 'voice' && (
              <>
            <label>
              Brain
              <select value={settings.model} onChange={(e) => update({ model: e.target.value as Settings['model'] })}>
                <option value="ultron-free">Cloud first (fast, free, auto-fallback)</option>
                <option value="qwen3.5:2b">Local only (private, slower)</option>
              </select>
            </label>

            <label>
              Speech recognition
              <select value={settings.ears} onChange={(e) => update({ ears: e.target.value as Settings['ears'] })}>
                <option value="browser">Instant (browser, live captions; audio goes to Microsoft/Google)</option>
                <option value="whisper">Offline, on this PC (recommended)</option>
              </select>
            </label>

            <label>
              Language you speak
              <select value={settings.lang} onChange={(e) => update({ lang: e.target.value as Settings['lang'] })}>
                <option value="en-IN">English (India)</option>
                <option value="en-GB">English (UK)</option>
                <option value="en-US">English (US)</option>
                <option value="hi-IN">Hindi (Lostvayne replies in Hinglish)</option>
              </select>
            </label>

            <label>
              Voice engine
              <select value={settings.engine} onChange={(e) => update({ engine: e.target.value as Settings['engine'] })}>
                <option value="ultron">Lostvayne (choose a voice below)</option>
                <option value="browser">Instant (browser neural voices)</option>
                <option value="kokoro">Kokoro (local, ~3 s per sentence)</option>
              </select>
            </label>

            {settings.engine === 'ultron' ? (
              <VoicePicker onChange={() => { ackAudio = null; }} />
            ) : settings.engine === 'browser' ? (
              <label>
                Voice
                <select value={settings.browserVoice} onChange={(e) => update({ browserVoice: e.target.value })}>
                  <option value="">Auto (best British voice)</option>
                  {voices
                    .filter((v) => /^en/i.test(v.lang))
                    .map((v) => (
                      <option key={v.name} value={v.name}>
                        {v.name.replace(/^Microsoft /, '')} · {v.lang}
                      </option>
                    ))}
                </select>
              </label>
            ) : (
              <label>
                Voice
                <select value={settings.kokoroVoice} onChange={(e) => update({ kokoroVoice: e.target.value })}>
                  {KOKORO_VOICES.map(([id, name]) => (
                    <option key={id} value={id}>
                      {name}
                    </option>
                  ))}
                </select>
              </label>
            )}

            {settings.engine !== 'ultron' && (
              <label>
                Speaking speed <output>{settings.rate.toFixed(2)}×</output>
                <input type="range" min="0.7" max="1.5" step="0.05" value={settings.rate} onChange={(e) => update({ rate: Number(e.target.value) })} />
              </label>
            )}

            <label>
              Lostvayne calls you
              <input value={settings.callMe} onChange={(e) => update({ callMe: e.target.value })} placeholder="sir" />
            </label>

            <label>
              Created by (stays on this PC)
              <input value={settings.creator} onChange={(e) => update({ creator: e.target.value })} placeholder="Your name" />
            </label>

            <label>
              Pause before Lostvayne answers <output>{(settings.pauseMs / 1000).toFixed(1)} s</output>
              <input type="range" min="500" max="3000" step="100" value={settings.pauseMs} onChange={(e) => update({ pauseMs: Number(e.target.value) })} />
            </label>

            <label className="jv-check">
              <input type="checkbox" checked={settings.findFiles} onChange={(e) => update({ findFiles: e.target.checked })} />
              Find files by voice, only on this PC
            </label>
            <label className="jv-check">
              <input type="checkbox" checked={settings.bargeIn} onChange={(e) => update({ bargeIn: e.target.checked })} />
              Interrupt Lostvayne by talking over it (best with headphones)
            </label>

            <label>
              Mic sensitivity <output>{['Noisy room', 'Low', 'Normal', 'High', 'Quiet room'][settings.sensitivity - 1]}</output>
              <input type="range" min="1" max="5" step="1" value={settings.sensitivity} onChange={(e) => update({ sensitivity: Number(e.target.value) })} />
            </label>

            <label className="jv-check">
              <input type="checkbox" checked={settings.wakeWord} onChange={(e) => update({ wakeWord: e.target.checked })} />
              Say “Lostvayne” to start (follow-ups within 30 s don’t need it)
            </label>

            <button className="jv-reset" onClick={() => update({ ...DEFAULTS, look: settings.look, orb: settings.orb })}>
              Reset these to defaults
            </button>
              </>
            )}
          </aside>
        </div>
      )}
    </div>
  );
}
