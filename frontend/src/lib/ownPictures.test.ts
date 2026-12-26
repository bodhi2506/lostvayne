import { afterEach, describe, expect, it, vi } from 'vitest';
import { ownPicture, unfit } from './ownPictures';

describe('own pictures', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('says what is wrong with a file before it is sent', () => {
    expect(unfit({ type: 'image/png', size: 100 })).toBe('');
    expect(unfit({ type: 'image/svg+xml', size: 100 })).toContain('PNG');
    expect(unfit({ type: '', size: 100 })).toContain('PNG');
    expect(unfit({ type: 'image/jpeg', size: 30_000_000 })).toContain('20 MB');
  });

  it('asks only this PC, once for each version, and again after a failure', async () => {
    const asked: string[] = [];
    let ok = false;
    vi.stubGlobal('fetch', (u: string) => { asked.push(u); return Promise.resolve(new Response('x', { status: ok ? 200 : 503 })); });
    vi.stubGlobal('URL', Object.assign(URL, { createObjectURL: () => 'blob:here' }));
    await expect(ownPicture('pride', 'figure', 1)).rejects.toThrow('503');
    ok = true;
    expect(await ownPicture('pride', 'figure', 1)).toBe('blob:here');
    await ownPicture('pride', 'figure', 1);
    await ownPicture('pride', 'figure', 2);
    expect(asked).toEqual(['1', '1', '2'].map((v) => `/v1/ultron/pictures/pride/figure?v=${v}`));
  });
});
