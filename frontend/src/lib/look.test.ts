import { describe, expect, it } from 'vitest';
import { cleanLook, hueMatrix, hueOf, LOOK, READY, readyOf, surprise, tone, turnOf, turnViolet, wordsOf } from './look';

describe('look', () => {
  it('takes over only what makes sense', () => {
    expect(cleanLook(undefined)).toEqual(LOOK);
    expect(cleanLook('x')).toEqual(LOOK);
    const l = cleanLook({ hero: 'clown', world: 'sky', night: 'url(x)', dragon: 900, text: 500, words: 'a'.repeat(300), letters: 'yes' });
    expect(l).toEqual({ ...LOOK, world: 'sky', dragon: 110, words: 'a'.repeat(80) });
    expect(cleanLook({ dragon: 5 }).dragon).toBe(60);
    expect(cleanLook({ dragon: null }).dragon).toBe(100);
  });
  it('knows a ready-made look again, whatever the size of the text', () => {
    for (const r of READY) expect(readyOf({ ...LOOK, ...r.look, text: 125, words: 'MINE' })).toBe(r.name);
    expect(readyOf({ ...LOOK, dragon: 75 })).toBeUndefined();
  });
  it('makes a line that is long enough and never empty', () => {
    expect(wordsOf('')[0]).toBe('WRATH');
    expect(wordsOf(' , ,')[0]).toBe('WRATH');
    const line = wordsOf('captain');
    expect(line.join('').length).toBeGreaterThanOrEqual(30);
    expect(line.length % 2).toBe(0);
    expect(new Set(line)).toEqual(new Set(['CAPTAIN']));
  });
  it('turns the night to the colour of the mode', () => {
    expect(Math.round(hueOf('#ff0000'))).toBe(0);
    expect(hueOf('#777777')).toBe(270);
    expect(tone(0, 0, 1, 0.5)).toBe('255, 0, 0');
    expect(tone(-125, 245, 1, 0.5)).toBe('0, 255, 0');
    expect(turnOf('ocean', '#ff0000')).toBe(-60);
    expect(turnOf('mode', '#ff0000')).toBe(90);
    for (const c of ['#ff2a1f', '#2fe39a', '#ff8a1f', '#4aa8ff', '#ff4fa3', '#a45cff', '#ffd25e']) expect(Math.abs(turnOf('mode', c))).toBeLessThanOrEqual(180);
  });
  it('turns the violet of a picture and leaves skin, hair and the red mark alone', () => {
    hueMatrix(0).forEach((v, i) => expect(v).toBeCloseTo(i % 4 ? 0 : 1, 5));
    const skin = [214, 160, 122, 255], mark = [190, 20, 48, 255], clear = [90, 20, 200, 0];
    const px = new Uint8ClampedArray([...skin, ...mark, ...clear, 120, 40, 220, 255]);
    turnViolet(px, -60);
    expect([...px.slice(0, 12)]).toEqual([...skin, ...mark, ...clear]);
    expect(px[14]).toBeGreaterThan(px[12] + 60); // blue now
    expect(px[13]).toBeGreaterThan(px[12]);
    for (const rim of [[90, 40, 255], [230, 40, 220], [150, 40, 240]]) { // every shade becomes gold, none of them green
      const one = new Uint8ClampedArray([...rim, 255]);
      turnViolet(one, 125);
      expect(one[0]).toBeGreaterThan(one[1]);
      expect(one[1]).toBeGreaterThan(one[2]);
    }
    const same = new Uint8ClampedArray([120, 40, 220, 255]);
    turnViolet(same, 0);
    expect(Math.abs(same[0] - 120) + Math.abs(same[2] - 220)).toBeLessThan(12);
  });
  it('surprises with something else that is still a page', () => {
    for (let i = 0; i < 200; i++) {
      const s = surprise({ ...LOOK, text: 125 });
      expect(s.night).not.toBe('violet');
      expect(s.text).toBe(125);
      expect(cleanLook(s)).toEqual(s);
    }
    expect(surprise(LOOK, () => 0.9999).dragon).toBeLessThanOrEqual(110);
  });
});
