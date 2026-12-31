import assert from 'node:assert/strict';
import { test } from 'node:test';
import { withoutNoise } from './numbers.ts';

test('numbers are shown without noise and as exact as they were typed', () => {
  assert.equal(withoutNoise(0.57 * 100, 1), 57);
  assert.equal(withoutNoise(33.25, 1), 33.25);
  assert.equal(withoutNoise(0.1 + 0.2, 0.05), 0.3);
  assert.equal(withoutNoise(0.00015, 0.0001), 0.00015);
  assert.equal(withoutNoise(-180, 1), -180);
});
