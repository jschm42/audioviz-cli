/** Which clips of the background loop are visible at a time. Depends on the time only. */
export interface Visible {
  /** Position in the list of clips. */
  clip: number;
  /** Counts on over all rounds, so that two showings of one clip can be told apart. */
  showing: number;
  /** Seconds since this showing began. */
  time: number;
}

export interface Moment {
  /** The clip that fades out, if any. */
  from: Visible | null;
  to: Visible;
  /** 0..1, how far `to` has faded in. */
  mix: number;
  /** Seconds until the next clip begins to show, and what it is. */
  next: Visible;
  nextIn: number;
}

/** `lengths` are the seconds each clip is on screen, fades included. */
export function momentAt(lengths: number[], transition: number, seconds: number): Moment {
  const count = lengths.length;
  const fade = Math.min(transition, Math.min(...lengths) / 2);
  const steps = lengths.map((length) => length - fade);
  const round = steps.reduce((sum, step) => sum + step, 0);
  const rounds = Math.floor(seconds / round);
  let time = seconds - rounds * round;
  let clip = 0;
  while (clip < count - 1 && time >= steps[clip]) time -= steps[clip++];
  const showing = rounds * count + clip;
  const fading = fade > 0 && time < fade && showing > 0;
  const before = (clip + count - 1) % count;
  return {
    from: fading ? { clip: before, showing: showing - 1, time: steps[before] + time } : null,
    to: { clip, showing, time },
    mix: fading ? time / fade : 1,
    next: { clip: (clip + 1) % count, showing: showing + 1, time: 0 },
    nextIn: steps[clip] - time,
  };
}
