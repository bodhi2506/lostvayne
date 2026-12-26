/** Small rules for joining spoken pieces into one question. The voice itself is judged on the server (turn.py). */

const DANGLING =
  /\b(?:which|that|and|or|but|to|for|the|a|an|of|with|like|from|in|on|at|by|about|because|so|if|when|where|my|your|some|into|related|want|need|is|are|can|please|just)[^\w?]*$/i;

/** The words themselves ask for more: "...repositories which". */
export function isUnfinished(text: string): boolean {
  return text.trim().split(/\s+/).length >= 3 && DANGLING.test(text);
}

/** "I want." + "The setup." -> "I want the setup." A pause makes speech to text end a sentence that goes on. */
export function joinWords(before: string, after: string): string {
  const a = before.trim();
  const b = after.trim();
  if (!a || !b) return a || b;
  // A held piece without a full stop was judged unfinished by its sound.
  if (!isUnfinished(a) && /[.!?…]$/.test(a)) return `${a} ${b}`;
  const first = /^(?:I\b|[A-Z][a-z]*[A-Z])/.test(b) ? b : b[0].toLowerCase() + b.slice(1);
  const open = a.replace(/[\s.…,]+$/, '');
  const twice = /[\w']+$/.exec(open)?.[0].toLowerCase() === /^[\w']+/.exec(first)?.[0].toLowerCase(); // "want you to" + "to tell me"
  return `${open} ${twice ? first.replace(/^[\w']+\s*/, '') : first}`.trim();
}

/** What the microphone loop knows about the sound right now (times in ms). */
export interface Ear {
  floor: number; // background noise
  aboveSince: number; // 0: nobody is speaking
  belowSince: number;
  loud: number; // time spent above the threshold since aboveSince
  last: number;
  speech: boolean;
  speechStart: number;
}

const ONSET_MS = 120; // this much voice is speech, not a click
export const DIP_MS = 130; // gaps between syllables: not the end of anything

/**
 * One look at the microphone level. Returns true at the moment speech begins.
 *
 * Only quiet teaches it the background noise. It once learned from the voice as well, and as every gap
 * between syllables restarted the count, a soft "tell me what is..." was taken for noise and ignored.
 */
export function listenFor(v: Ear, level: number, t: number, base: number): boolean {
  const step = v.last ? Math.min(t - v.last, 100) : 0;
  v.last = t;
  if (level <= Math.max(base, v.floor * 3)) {
    if (!v.speech) v.floor = v.floor * 0.95 + level * 0.05;
    if (!v.belowSince) v.belowSince = t;
    if (t - v.belowSince > DIP_MS) v.aboveSince = 0;
    return false;
  }
  if (!v.speech) v.floor = v.floor * 0.999 + Math.min(level, 0.05) * 0.001; // a fan that stays on is noise in the end
  v.belowSince = 0;
  if (!v.aboveSince) {
    v.aboveSince = t;
    v.loud = 0;
  } else v.loud += step;
  if (v.speech || v.loud <= ONSET_MS) return false;
  v.speech = true;
  v.speechStart = v.aboveSince;
  return true;
}

/** You are talking to somebody else for a moment. ("One moment" is what Lostvayne itself says.) */
const T = '(?:secs?|seconds?|mins?|minutes?|bit|while)';
const HOLD = new RegExp(
  `^\\W*(?:(?:hey|okay|ok|oh|please|sorry|just|no|lost ?(?:vein|vayne))\\W+)*(?:wait(?: (?:a|one|for a|just a) (?:${T}|moment))?|hold on(?: (?:a|one|for a) (?:${T}|moment))?` +
    `|hang on(?: (?:a|one) (?:${T}|moment))?|(?:one|just a|just one) ${T}|just a moment|give me (?:a|one) (?:${T}|moment)|ek (?:sec|second|min|minute)(?: ruko)?` +
    `|(?:zara )?ruko(?: zara| ek minute)?|i'?m (?:talking|speaking) to (?:someone|somebody)(?: else)?|(?:i'?m )?not (?:talking to )?you)` +
    `(?:\\W+(?:please|sir|lost ?(?:vein|vayne)|wait|now))*(?:\\W+[a-z]{3,12})?\\W*$`,
  'i',
);
export const wantsHold = (text: string): boolean => HOLD.test(text);

/** ...and back again. Its name works as well. */
const BACK =
  /^\W*(?:(?:okay|ok|hey|alright|right|so|yes|yeah)\W+)*(?:i'?m back|i am back|(?:please )?(?:continue|resume|carry on|go on)|you can (?:continue|listen|go on)|where were we|back to (?:you|it))\b.{0,24}$/i;
const NAME = /\b(?:lost|loss|lust|last) ?(?:vayne|vein|vain|vane|vayn|wayne|bane)\b/i;
export const isBack = (text: string): boolean => BACK.test(text) || NAME.test(text);

/** The new words of *whole*, of which *held* was heard before: "stop" at its end is still a stop. */
export function tailOf(held: string, whole: string): string {
  const had = held.trim() ? held.trim().split(/\s+/).length : 0;
  return whole.trim().split(/\s+/).slice(had).join(' ');
}

/** Drops a question you were still in the middle of. */
export const NEVER_MIND = /^\W*(?:cancel(?: that| it)?|never ?mind|forget (?:it|that|about it)|leave it)\W*$/i;

/** An answer to something Lostvayne asked; it may be acted on at once. */
export function isAnswer(text: string): boolean {
  return /^\W*(?:yes|yeah|yep|ok(?:ay)?|sure|send|confirm|do it|go ahead|no|nope|cancel|haan|nahi)\b/i.test(text) && text.trim().split(/\s+/).length <= 5;
}
