import type { TextStyle } from './project';

/** How far a text rises, in font sizes, and how small it is before it zooms in. */
const RISE = 0.8;
const SMALLEST = 0.6;

/** 0..1, how far a text that is visible for `length` seconds has appeared. Short ones are complete in the middle. */
export function appearedAt(style: TextStyle, time: number, length: number): number {
  if (style.animation === 'none') return 1;
  const seconds = Math.min(style.animation_seconds, length / 2);
  return seconds > 0 ? Math.max(0, Math.min(1, time / seconds)) : 1;
}

/** Place and visibility of a text that has not completely appeared; `shift` is in font sizes, downwards. */
export function poseOf(animation: TextStyle['animation'], appeared: number): { shift: number; scale: number; alpha: number } {
  const rest = (1 - appeared) ** 3; // fast at first, then slower
  if (animation === 'rise') return { shift: RISE * rest, scale: 1, alpha: 1 - rest };
  if (animation === 'zoom') return { shift: 0, scale: 1 - (1 - SMALLEST) * rest, alpha: 1 - rest };
  return { shift: 0, scale: 1, alpha: 1 };
}

const LETTERS = new Intl.Segmenter(undefined, { granularity: 'grapheme' });

/** The part of the rows that is already written, for the animations by word and by letter. */
export function writtenRows(rows: string[], animation: TextStyle['animation'], appeared: number): string[] {
  if (appeared >= 1 || (animation !== 'words' && animation !== 'letters')) return rows;
  const split = (row: string) => (animation === 'words' ? row.match(/\s*\S+/g) ?? [] : [...LETTERS.segment(row)].map((part) => part.segment));
  const parts = rows.map(split);
  let left = Math.ceil(appeared * parts.flat().length);
  return parts.map((row) => {
    const written = row.slice(0, left).join('');
    left -= Math.min(left, row.length);
    return written;
  });
}
