import type { Short } from './project';

/** The size YouTube, Instagram and TikTok expect. */
export const SHORT_SIZE = { width: 1080, height: 1920 };
/** Same as MAX_SHORT_SECONDS in clipweaver/studio/projects.py. */
export const MAX_SHORT_SECONDS = 180;
export const MAX_SHORTS = 20;

/** The frames of a Short. It is shorter than wanted if the song ends before; `count` is 0 if it starts after the end. */
export function framesOf({ start, seconds }: Short, fps: number, frameCount: number): { first: number; count: number } {
  const first = Math.round(start * fps);
  return { first, count: Math.max(0, Math.min(Math.round(seconds * fps), frameCount - first)) };
}
