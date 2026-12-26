import { describe, expect, it } from 'vitest';
import { isAnswer, isUnfinished, joinWords, listenFor, NEVER_MIND, isBack, tailOf, wantsHold, type Ear } from './listening';

describe('noticing a voice', () => {
  const ear = (): Ear => ({ floor: 0.005, aboveSince: 0, belowSince: 0, loud: 0, last: 0, speech: false, speechStart: 0 });
  /** Feeds levels, one every 43 ms, and returns when speech was noticed (ms), or -1. */
  const feed = (v: Ear, levels: number[], from = 1000) => {
    const n = levels.findIndex((level, k) => listenFor(v, level, from + k * 43, 0.018));
    return n < 0 ? -1 : n * 43;
  };
  it('hears a voice with gaps between its syllables', () => {
    // two looks loud, two quiet: the rhythm that was once taken for noise
    const at = feed(ear(), Array.from({ length: 50 }, (_, k) => (k % 4 < 2 ? 0.12 : 0.012)));
    expect(at).toBeGreaterThan(0);
    expect(at).toBeLessThan(600);
  });
  it('does not take a voice for background noise', () => {
    const v = ear();
    for (let k = 0; k < 200; k++) {
      listenFor(v, k % 4 < 2 ? 0.12 : 0.012, 1000 + k * 43, 0.018);
      v.speech = false;
    }
    expect(v.floor).toBeLessThan(0.02);
  });
  it('ignores clicks and typing, and learns a steady hum', () => {
    expect(feed(ear(), Array.from({ length: 100 }, (_, k) => (k % 6 === 0 ? 0.2 : 0.004)))).toBe(-1);
    const v = ear();
    expect(feed(v, Array.from({ length: 200 }, () => 0.016))).toBe(-1);
    expect(v.floor).toBeCloseTo(0.016, 3);
  });
});

describe('joining spoken pieces', () => {
  it('makes one question of a sentence with pauses in it', () => {
    let q = '';
    for (const piece of ['I want like the setup for Lost Vein.', 'So I just.', 'The setup.']) q = joinWords(q, piece);
    expect(q).toBe('I want like the setup for Lost Vein. So I just the setup.');
  });
  it('keeps "I" and names as they are, and copes with silence', () => {
    expect(joinWords('Search GitHub and', 'I will pick one.')).toBe('Search GitHub and I will pick one.');
    expect(joinWords('Look for the', 'OpenJarvis repo.')).toBe('Look for the OpenJarvis repo.');
    expect(joinWords('What is my IP?', '')).toBe('What is my IP?');
    expect(joinWords('', '  Hello. ')).toBe('Hello.');
  });
  it('goes on with a sentence that only sounded unfinished', () => {
    expect(joinWords('search repositories rather than this', 'This will be useful.')).toBe('search repositories rather than this will be useful.');
    expect(joinWords('What is the time now?', 'Thank you.')).toBe('What is the time now? Thank you.');
  });
  it('does not say the word at the join twice', () => {
    expect(joinWords('I just want you to.', 'To tell me the capital.')).toBe('I just want you to tell me the capital.');
    expect(joinWords('Is that the', 'The.')).toBe('Is that the .');
  });
  it('hears when the words want more', () => {
    expect(isUnfinished('So just check the E drive and')).toBe(true);
    expect(isUnfinished('to gain more access or more like')).toBe(true);
    expect(isUnfinished('What is that for?')).toBe(false);
    expect(isUnfinished('Go on')).toBe(false);
  });
  it('knows an answer from a question', () => {
    expect(isAnswer('Yes, send it.')).toBe(true);
    expect(isAnswer('Go ahead.')).toBe(true);
    expect(isAnswer('No I want you to look for something else on GitHub')).toBe(false);
    expect(isAnswer('Nobody called?')).toBe(false);
    expect(NEVER_MIND.test('Never mind.')).toBe(true);
    expect(NEVER_MIND.test('Cancel my meeting tomorrow')).toBe(false);
  });
});

describe('wait a sec', () => {
  it('knows when you turn to somebody else, and when you are back', () => {
    for (const t of ['Wait a sec.', 'Hold on a minute', 'One second please', 'Okay, wait a second, Bobby.', 'ruko zara', "I'm talking to someone else"]) expect(wantsHold(t), t).toBe(true);
    for (const t of ['One moment, sir.', 'Wait for the download and open it', 'How many seconds are in a day']) expect(wantsHold(t), t).toBe(false);
    for (const t of ["I'm back.", 'Okay, you can continue now', 'Hey Lost Vein']) expect(isBack(t), t).toBe(true);
    for (const t of ['He came back yesterday', 'Shall we go for lunch at one?']) expect(isBack(t), t).toBe(false);
  });
  it('finds the new words of a sentence heard as a whole', () => {
    expect(tailOf('Search GitHub for', 'Search GitHub for voice models. Stop.')).toBe('voice models. Stop.');
    expect(tailOf('', 'Stop.')).toBe('Stop.');
  });
});
