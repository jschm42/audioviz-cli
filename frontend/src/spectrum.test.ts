import assert from 'node:assert/strict';
import { test } from 'node:test';
import { arrange, held, resample } from './spectrum.ts';

const close = (actual: ArrayLike<number>, expected: number[]) => {
  assert.equal(actual.length, expected.length);
  expected.forEach((value, i) => assert.ok(Math.abs(actual[i] - value) < 1e-6, `${actual[i]} is not ${value}`));
};

test('64 bars over all frequencies are the measured values', () => {
  const bins = Array.from({ length: 64 }, (_, i) => ((i * 37) % 64) / 64);
  assert.deepEqual(resample(bins, 40, 16000, 64), bins);
});

test('fewer bars keep the loudest frequency, more bars go smoothly from one to the next', () => {
  assert.deepEqual(resample([0.1, 0.9, 0.3, 0.2], 40, 16000, 2), [0.9, 0.3]);
  close(resample([0, 1], 40, 16000, 4), [0, 0.25, 0.75, 1]);
});

test('a smaller range leaves out the other frequencies', () => {
  close(resample([1, 0.2, 0.4, 1], 40 * 400 ** 0.25, 40 * 400 ** 0.75, 2), [0.2, 0.4]);
});

test('low frequencies can be anywhere', () => {
  const bars = (count: number) => [1, 2, 3, 4, 5].slice(0, count);
  assert.deepEqual(arrange(5, 'falling', bars), [5, 4, 3, 2, 1]);
  assert.deepEqual(arrange(5, 'center', bars), [3, 2, 1, 2, 3]);
  assert.deepEqual(arrange(4, 'center', bars), [2, 1, 1, 2]);
  assert.deepEqual(arrange(5, 'edges', bars), [1, 2, 3, 2, 1]);
});

test('loud moments stay and then fall, whichever frame is drawn first', () => {
  const at = (frame: number) => [frame === 2 ? 1 : 0];
  const fall = (frame: number, hold: number) => held(at, frame, 10, hold, 1)[0];
  close([1, 2, 4, 12, 20].map((frame) => fall(frame, 0)), [0, 1, 0.8, 0, 0]);
  close([4, 7, 9].map((frame) => fall(frame, 0.5)), [1, 1, 0.8]);
  assert.equal(held(at, 3, 10, 0, 0)[0], 0); // off
});
