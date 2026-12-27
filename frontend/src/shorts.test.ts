import assert from 'node:assert/strict';
import { test } from 'node:test';
import { framesOf } from './shorts.ts';

test('a short covers whole frames of the song', () => {
  assert.deepEqual(framesOf({ start: 10, seconds: 30 }, 25, 5000), { first: 250, count: 750 });
  assert.deepEqual(framesOf({ start: 1.01, seconds: 1 }, 30, 5000), { first: 30, count: 30 });
});

test('a short ends with the song', () => {
  assert.deepEqual(framesOf({ start: 9, seconds: 30 }, 30, 300), { first: 270, count: 30 });
  assert.equal(framesOf({ start: 10, seconds: 30 }, 30, 300).count, 0);
  assert.equal(framesOf({ start: 99, seconds: 30 }, 30, 300).count, 0);
});
