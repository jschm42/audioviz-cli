import assert from 'node:assert/strict';
import { test } from 'node:test';
import { momentAt } from './loop.ts';

test('clips follow each other, fade and start over', () => {
  const at = (seconds: number) => momentAt([4, 6], 1, seconds); // begins at 0, 3, 8, 11 …
  assert.deepEqual([at(0).from, at(0).to, at(0).mix], [null, { clip: 0, showing: 0, time: 0 }, 1]);
  assert.deepEqual(at(3.5).from, { clip: 0, showing: 0, time: 3.5 });
  assert.deepEqual([at(3.5).to, at(3.5).mix], [{ clip: 1, showing: 1, time: 0.5 }, 0.5]);
  assert.equal(at(5).from, null);
  assert.deepEqual([at(8.25).from, at(8.25).to.clip, at(8.25).mix], [{ clip: 1, showing: 1, time: 5.25 }, 0, 0.25]);
  assert.deepEqual([at(7).next.clip, at(7).nextIn], [0, 1]);
});

test('hard cuts, and fades longer than a clip', () => {
  assert.deepEqual(momentAt([2, 2], 0, 2), {
    from: null, to: { clip: 1, showing: 1, time: 0 }, mix: 1, next: { clip: 0, showing: 2, time: 0 }, nextIn: 2,
  });
  assert.equal(momentAt([1, 8], 5, 0.75).mix, 0.5); // at most half of the shortest clip
});

test('a single clip fades into itself', () => {
  const moment = momentAt([5], 1, 4.5);
  assert.deepEqual([moment.from, moment.to], [{ clip: 0, showing: 0, time: 4.5 }, { clip: 0, showing: 1, time: 0.5 }]);
});
