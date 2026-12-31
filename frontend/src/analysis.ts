export interface SongInfo {
  duration: number;
  fps: number;
  frameCount: number;
  layout: { stride: number; scalars: string[]; spectrum: number; waveform: number };
}

export const AUDIO_SOURCES = ['level', 'bass', 'mid', 'treble', 'onset', 'beat'] as const;
export type AudioSource = (typeof AUDIO_SOURCES)[number];

export interface AudioFrame {
  scalars: Record<AudioSource, number>;
  spectrum: Float32Array;
  waveform: Float32Array;
}

/** Reads the per-frame features that the server computed once for the whole song. */
export class AnalysisTrack {
  readonly frameCount: number;

  constructor(readonly info: SongInfo, private readonly data: Float32Array) {
    const { stride, scalars } = info.layout;
    if (data.length !== stride * info.frameCount) throw new Error('Audio analysis has an unexpected size');
    if (AUDIO_SOURCES.some((name, i) => scalars[i] !== name)) throw new Error('Audio analysis layout mismatch');
    this.frameCount = info.frameCount;
  }

  /** Only the spectrum, for those who look at many frames. */
  spectrum(index: number): Float32Array {
    const { stride, spectrum } = this.info.layout;
    const start = stride * Math.min(Math.max(index, 0), this.frameCount - 1) + AUDIO_SOURCES.length;
    return this.data.subarray(start, start + spectrum);
  }

  frame(index: number): AudioFrame {
    const { stride, spectrum, waveform } = this.info.layout;
    const start = stride * Math.min(Math.max(index, 0), this.frameCount - 1);
    const spectrumAt = start + AUDIO_SOURCES.length;
    return {
      scalars: Object.fromEntries(
        AUDIO_SOURCES.map((name, i) => [name, this.data[start + i]]),
      ) as Record<AudioSource, number>,
      spectrum: this.spectrum(index),
      waveform: this.data.subarray(spectrumAt + spectrum, spectrumAt + spectrum + waveform),
    };
  }
}
