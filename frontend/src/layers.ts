import type { Layer } from './project';

/** Without a song there is a single frame, which would be the start of every fade. */
const SHORTEST_SONG = 1;

/** 0..1 at `time` of something that is visible for `length` seconds. Short ones still get to 1 in the middle. */
export function fadeAt(time: number, length: number, fade: number): number {
  const seconds = Math.min(fade, length / 2);
  return seconds > 0 ? Math.max(0, Math.min(1, time / seconds, (length - time) / seconds)) : 1;
}

/** When each item of a sequence begins, and last the length of the whole sequence. */
export function startsOf(items: { seconds: number }[]): number[] {
  const starts = [0];
  for (const item of items) starts.push(starts.at(-1)! + item.seconds);
  return starts;
}

/** Which items are visible at a time, and how much. */
export function visibleAt<T extends { seconds: number }>(
  layer: Layer<T>, seconds: number, duration: number,
): { items: T[]; opacity: number } {
  const { items, mode, repeat } = layer;
  const fade = duration < SHORTEST_SONG ? 0 : layer.fade;
  if (mode === 'together') return { items, opacity: fadeAt(seconds, duration, fade) };
  const starts = startsOf(items);
  const round = starts.at(-1)!;
  if (!round || (!repeat && seconds >= round)) return { items: [], opacity: 0 };
  const time = seconds % round;
  const index = items.findLastIndex((_, i) => starts[i] <= time);
  // The song can end in the middle of an item, which then fades out with it.
  const left = duration - (seconds - time + starts[index]);
  return { items: [items[index]], opacity: fadeAt(time - starts[index], Math.min(items[index].seconds, left), fade) };
}
