/** Sentences marked with this invisible sign, like a description of the screen, must not leave this PC. */
export const PRIVATE = '\u2063';

/** An earlier answer as a cloud model may see it: without what was private in it. */
export function forCloud(text: string): string {
  const at = text.indexOf(PRIVATE);
  return at < 0 ? text : `${text.slice(0, at).trimEnd()} (A private answer. It stays on this PC.)`.trim();
}
