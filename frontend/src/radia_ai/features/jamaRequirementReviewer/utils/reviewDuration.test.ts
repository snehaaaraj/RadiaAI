import { describe, expect, it } from 'vitest';
import { formatReviewDuration } from './reviewDuration';

describe('formatReviewDuration', () => {
  it.each([
    [0, '0.0 s'],
    [42_349, '42.3 s'],
    [59_949, '59.9 s'],
    [60_000, '1 min 00 s'],
    [125_400, '2 min 05 s'],
  ])('formats %i ms as %s', (ms, expected) => {
    expect(formatReviewDuration(ms)).toBe(expected);
  });
});
