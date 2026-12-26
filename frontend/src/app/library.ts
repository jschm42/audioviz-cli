import type { Effect } from '../effects';

/** Mirrors LibraryEntry in clipweaver/studio/library.py. */
export interface LibraryEntry {
  effect: Effect;
  prompt: string;
  comment: string;
  cost: number;
  created: number;
  thumbnail: string;
}
