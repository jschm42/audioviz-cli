import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { Layer, TextItem } from './project.ts';
import { visibleAt } from './layers.ts';

const items = [['a', 4], ['b', 6]].map(([content, seconds]) => ({ content, seconds })) as TextItem[];
const layer = (changes: Partial<Layer<TextItem>>): Layer<TextItem> => ({ enabled: true, mode: 'sequence', repeat: true, fade: 0, items, ...changes });
const shown = (changes: Partial<Layer<TextItem>>, seconds: number, duration = 100) => {
  const { items: visible, opacity } = visibleAt(layer(changes), seconds, duration);
  return [visible.map((item) => item.content).join(''), opacity];
};

test('texts at the same time stay for the whole song and fade with it', () => {
  assert.deepEqual(shown({ mode: 'together' }, 0), ['ab', 1]);
  assert.deepEqual([0, 1, 50, 99].map((at) => shown({ mode: 'together', fade: 2 }, at)[1]), [0, 0.5, 1, 0.5]);
});

test('a sequence changes the text and starts over', () => {
  assert.deepEqual([0, 3.9, 4, 9.9, 10, 14].map((at) => shown({}, at)[0]), ['a', 'a', 'b', 'b', 'a', 'b']);
  assert.deepEqual(shown({ repeat: false }, 10), ['', 0]);
  assert.deepEqual(shown({ items: [] }, 0), ['', 0]);
});

test('every text of a sequence fades in and out', () => {
  assert.deepEqual([4, 4.5, 7, 9.5].map((at) => shown({ fade: 1 }, at)[1]), [0, 0.5, 1, 0.5]);
  assert.equal(shown({ fade: 5 }, 2)[1], 1); // a short text is fully visible in the middle
  assert.equal(shown({ fade: 1 }, 6.5, 7)[1], 0.5); // the song ends during the text
});

test('tells since when a text is visible and how long it stays', () => {
  const since = (changes: Partial<Layer<TextItem>>, seconds: number, duration: number) => {
    const { time, length } = visibleAt(layer(changes), seconds, duration);
    return [time, length];
  };
  assert.deepEqual(since({}, 15, 100), [1, 6]);
  assert.deepEqual(since({}, 5, 7), [1, 3]); // the song ends during the text
  assert.deepEqual(since({ mode: 'together' }, 5, 100), [5, 100]);
  assert.deepEqual(since({}, 0, 1 / 30), [Infinity, Infinity]); // without a song
});

test('without a song the texts are visible', () => {
  assert.deepEqual(shown({ fade: 2 }, 0, 1 / 30), ['a', 1]);
  assert.deepEqual(shown({ mode: 'together', fade: 2 }, 0, 1 / 30), ['ab', 1]);
});
