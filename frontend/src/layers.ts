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

export interface Visible<T> {
  items: T[];
  opacity: number;
  /** Seconds since the items appeared, and how long they stay. */
  time: number;
  length: number;
}

export const NOTHING: Visible<never> = { items: [], opacity: 0, time: 0, length: 0 };

/** Which items are visible at a time, how much and since when. */
export function visibleAt<T extends { seconds: number }>(
  layer: Layer<T>, seconds: number, duration: number,
): Visible<T> {
  const { items, mode, repeat } = layer;
  const silent = duration < SHORTEST_SONG;
  const fade = silent ? 0 : layer.fade;
  // Without a song, everything has already appeared.
  const since = (time: number, length: number) => (silent ? { time: Infinity, length: Infinity } : { time, length });
  if (mode === 'together') return { items, opacity: fadeAt(seconds, duration, fade), ...since(seconds, duration) };
  const starts = startsOf(items);
  const round = starts.at(-1)!;
  if (!round || (!repeat && seconds >= round)) return NOTHING;
  const time = seconds % round;
  const index = items.findLastIndex((_, i) => starts[i] <= time);
  // The song can end in the middle of an item, which then fades out with it.
  const left = duration - (seconds - time + starts[index]);
  const [shown, length] = [time - starts[index], Math.min(items[index].seconds, left)];
  return { items: [items[index]], opacity: fadeAt(shown, length, fade), ...since(shown, length) };
}
