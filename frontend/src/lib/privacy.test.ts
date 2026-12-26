import { expect, test } from 'vitest';
import { forCloud, PRIVATE } from './privacy';

test('a private answer never goes back to a cloud model', () => {
  expect(forCloud('It is four o\u2019clock.')).toBe('It is four o\u2019clock.');
  const sent = forCloud(`I looked. ${PRIVATE}Your bank page is open. ${PRIVATE}It shows 200.`);
  expect(sent).toContain('I looked.');
  expect(sent).not.toMatch(/bank|200/);
  expect(forCloud(`${PRIVATE}A letter to Riya.`)).not.toContain('Riya');
});
