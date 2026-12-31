import type { Visualizer } from './project';

/** Lowest and highest frequency of the analysis, see `edges` in clipweaver/studio/analysis.py. */
const LOWEST_HZ = 40;
const HIGHEST_HZ = 16000;
/** Seconds in which a peak marker falls from the top to the bottom. */
const PEAK_FALL = 1.5;
export const MAX_BARS = 128;

type Bins = ArrayLike<number>;
/** The spectrum of a frame of the song. */
export type SpectrumAt = (frame: number) => Bins;

/**
 * Loud moments stay for `hold` seconds and then fall within `fall` seconds. This looks back from the
 * frame instead of remembering the last one, so that a jump in the preview shows the same as the export.
 */
export function held(at: SpectrumAt, frame: number, fps: number, hold: number, fall: number): Float32Array {
  const result = Float32Array.from(at(frame));
  const reach = Math.min(frame, Math.ceil((hold + fall) * fps));
  for (let back = 1; back <= reach; back++) {
    const late = Math.max(0, back / fps - hold);
    const lost = late > 0 ? late / fall : 0;
    if (lost >= 1) break;
    const bins = at(frame - back);
    for (let i = 0; i < result.length; i++) result[i] = Math.max(result[i], bins[i] - lost);
  }
  return result;
}

/** Splits the frequencies between `low` and `high` into bars of the same musical width. */
export function resample(bins: Bins, low: number, high: number, count: number): number[] {
  const position = (hz: number) => (bins.length * Math.log(hz / LOWEST_HZ)) / Math.log(HIGHEST_HZ / LOWEST_HZ);
  const from = position(low);
  const width = (position(high) - from) / count;
  return Array.from({ length: count }, (_, i) => {
    const start = from + width * i;
    return width >= 1 ? loudest(bins, start, start + width) : between(bins, start + width / 2 - 0.5);
  });
}

function loudest(bins: Bins, start: number, end: number): number {
  let result = 0;
  // The small distance keeps rounding errors from adding a neighbor.
  const last = Math.min(bins.length, Math.ceil(end - 1e-6));
  for (let i = Math.floor(start + 1e-6); i < last; i++) result = Math.max(result, bins[i]);
  return result;
}

function between(bins: Bins, at: number): number {
  const inside = Math.min(Math.max(at, 0), bins.length - 1);
  const i = Math.floor(inside);
  const next = bins[Math.min(i + 1, bins.length - 1)];
  return bins[i] + (next - bins[i]) * (inside - i);
}

/** Puts the bars, given from low to high, in the chosen order. */
export function arrange(count: number, order: Visualizer['order'], bars: (count: number) => number[]): number[] {
  if (order === 'rising') return bars(count);
  if (order === 'falling') return bars(count).reverse();
  const half = bars(Math.ceil(count / 2));
  const right = order === 'center' ? half : half.toReversed();
  return [...right.toReversed(), ...right.slice(count % 2)];
}

/** Height and peak marker of every bar, 0..1, as pairs. */
export function barsAt(look: Visualizer, at: SpectrumAt, frame: number, fps: number): Float32Array {
  const heights = (bins: Bins) => arrange(look.bars, look.order, (count) =>
    resample(bins, look.low, look.high, count).map((loud) => Math.min(1, loud ** look.contrast * look.gain)));
  const now = heights(held(at, frame, fps, 0, look.fall));
  // A marker never falls faster than its bar.
  const peaks = look.peak_hold > 0 ? heights(held(at, frame, fps, look.peak_hold, Math.max(PEAK_FALL, look.fall))) : now;
  return Float32Array.from(now.flatMap((height, i) => [height, peaks[i]]));
}
