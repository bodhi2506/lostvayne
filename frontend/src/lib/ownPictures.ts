/** The pictures the user chose for a mode. The server of this PC keeps them (src/ultron/server/own_pictures.py); they go nowhere else. */
import { authHeaders } from './api';

export type Mine = { figure?: { aspect: number; v: number }; mark?: { aspect: number; v: number } };
export type Kind = 'figure' | 'mark';
export type Part = Kind | 'eyes' | 'bust' | 'blade';
export const KINDS = ['image/png', 'image/jpeg', 'image/webp'];
const MOST = 20_000_000;

const got = new Map<string, Promise<string>>();
/** An address the page can show. It is asked for like everything else from the server, and only once. */
export function ownPicture(mode: string, part: Part, v: number): Promise<string> {
  const url = `/v1/ultron/pictures/${mode}/${part}?v=${v}`, before = got.get(url);
  if (before) return before;
  const now = fetch(url, { headers: authHeaders() }).then(async (r) => {
    if (!r.ok) throw new Error(String(r.status));
    return URL.createObjectURL(await r.blob());
  });
  now.catch(() => got.delete(url));
  got.set(url, now);
  return now;
}

/** What is wrong with a file before it is sent, or ''. */
export const unfit = (f: { type: string; size: number }): string =>
  !KINDS.includes(f.type) ? 'PNG, JPG and WebP work.' : f.size > MOST ? 'That picture is larger than 20 MB. Please take a smaller one.' : '';
