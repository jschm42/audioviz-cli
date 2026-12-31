import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { TextStyle } from './project.ts';
import { appearedAt, poseOf, writtenRows } from './text-animation.ts';

const style = (animation: TextStyle['animation']) => ({ animation, animation_seconds: 2 }) as TextStyle;

test('a text appears in its time, and a short one until its middle', () => {
  assert.deepEqual([0, 1, 2, 9].map((at) => appearedAt(style('rise'), at, 10)), [0, 0.5, 1, 1]);
  assert.equal(appearedAt(style('rise'), 0.5, 1), 1);
  assert.equal(appearedAt(style('none'), 0, 10), 1);
  assert.equal(appearedAt(style('rise'), Infinity, Infinity), 1); // without a song
});

test('every animation ends with the unchanged text', () => {
  for (const animation of ['none', 'rise', 'zoom', 'words', 'letters'] as const) {
    assert.deepEqual(poseOf(animation, 1), { shift: 0, scale: 1, alpha: 1 });
    assert.deepEqual(writtenRows(['one two', 'three'], animation, 1), ['one two', 'three']);
  }
  assert.equal(poseOf('rise', 0).alpha, 0);
  assert.ok(poseOf('zoom', 0.2).scale < poseOf('zoom', 0.5).scale);
});

test('words and letters are written one after the other across the rows', () => {
  const words = (appeared: number) => writtenRows(['one two', 'three'], 'words', appeared);
  assert.deepEqual(words(0), ['', '']);
  assert.deepEqual(words(0.3), ['one', '']);
  assert.deepEqual(words(0.6), ['one two', '']);
  assert.deepEqual(words(0.9), ['one two', 'three']);
  assert.deepEqual(writtenRows(['a👩‍🚀b', ''], 'letters', 0.5), ['a👩‍🚀', '']); // an emoji is one letter
});
