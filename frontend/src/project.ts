import type { SongInfo } from './analysis';
import type { Effect } from './effects';

/** Mirrors clipweaver/studio/projects.py; the server refuses unknown or missing fields. */
export interface TextStyle {
  font: string | null;
  bold: boolean;
  size: number;
  color: string;
  align: 'left' | 'center' | 'right';
  x: number;
  y: number;
  shadow_color: string;
  shadow_opacity: number;
  shadow_blur: number;
  shadow_x: number;
  shadow_y: number;
  border_color: string;
  border_width: number;
  box: boolean;
  box_color: string;
  box_opacity: number;
  box_padding: number;
  /** Of the finished text, together with its shadow, glow, border and box. */
  opacity: number;
  /** Runs from `color` to `color_end`. */
  gradient: 'none' | 'vertical' | 'horizontal';
  color_end: string;
  glow_color: string;
  glow_opacity: number;
  glow_size: number;
  /** How the text appears, and how many seconds that takes. */
  animation: 'none' | 'rise' | 'zoom' | 'words' | 'letters';
  animation_seconds: number;
}

/** Things that are visible at the same time or one after the other. */
export interface Layer<T extends { seconds: number }> {
  enabled: boolean;
  mode: 'together' | 'sequence';
  /** Starts a sequence over until the song ends. */
  repeat: boolean;
  /** Seconds to fade in and out; 0 is off. */
  fade: number;
  items: T[];
}

export interface TextItem {
  content: string;
  /** Seconds on screen in a sequence, fades included. */
  seconds: number;
  style: TextStyle;
}

export interface ImageItem {
  src: string;
  /** Seconds on screen in a sequence, fades included. */
  seconds: number;
  /** The longer side of the image in percent of the shorter video side. */
  size: number;
  x: number;
  y: number;
  opacity: number;
  /** Degrees, clockwise. */
  rotation: number;
  /** Radius in percent of the shorter image side. */
  corners: number;
  /** Off at 0. Softness and offsets are percent of the shorter image side. */
  shadow_color: string;
  shadow_opacity: number;
  shadow_blur: number;
  shadow_x: number;
  shadow_y: number;
}

export interface Clip {
  src: string;
  /** Seconds on screen; null shows a video in full length. */
  duration: number | null;
}

export const isVideo = (path: string) => /\.(mp4|m4v|mov|webm|mkv)$/i.test(path);

export interface Background {
  clips: Clip[];
  transition: number;
  fit: 'cover' | 'contain';
  brightness: number;
  color: string;
}

export interface Visualizer {
  enabled: boolean;
  style: 'bars' | 'mirror' | 'line' | 'area';
  color: string;
  color_end: string;
  opacity: number;
  x: number;
  y: number;
  width: number;
  height: number;
  thickness: number;
  gain: number;
}

export interface Dynamics {
  mode?: 'compand' | 'acompressor';
  enabled?: boolean;
  threshold: number;
  noise_floor: number;
  ratio: number;
  attack: number;
  release: number;
}

export interface Mastering {
  enabled: boolean;
  sample_rate: number;
  highpass: number;
  highpass_poles: number;
  lowpass: number | null;
  compressor: Dynamics;
  expander: Dynamics;
  eq: { enabled: boolean; curve: { freq: number; gain: number }[] };
  limiter: { limit_db: number; attack: number; release: number; auto_level: boolean };
  loudnorm: { I: number; TP: number; LRA: number };
  codec: string;
  bitrate: string;
  wav: { codec: string | null; bit_depth: number };
}

/** A part of the song that becomes a portrait video of its own, in seconds. */
export interface Short {
  start: number;
  seconds: number;
}

/** Saved inside every exported video. */
export interface Rights {
  copyright: string;
  license: string;
  ai: 'none' | 'edited' | 'created';
}

export interface Project {
  version: 2;
  title: string;
  audio: string | null;
  background: Background;
  effect: Effect | null;
  effect_opacity: number;
  visualizer: Visualizer;
  images: Layer<ImageItem>;
  text: Layer<TextItem>;
  lyrics: { enabled: boolean; text: string; offset: number; fade: number; style: TextStyle };
  canvas: { width: number; height: number; fps: number };
  export: { filename: string; video_mbit: number; audio_kbps: number; srt: boolean; shorts: Short[] };
  rights: Rights;
  mastering: Mastering;
}

export interface LyricLine {
  start: number;
  end: number;
  text: string;
}

/** What the renderer needs to draw; fonts are sent separately. */
export interface Scene {
  background: Background;
  effect: Effect | null;
  effectOpacity: number;
  visualizer: Visualizer;
  images: Layer<ImageItem> | null;
  text: Layer<TextItem> | null;
  lyrics: { lines: LyricLine[]; offset: number; fade: number; style: TextStyle } | null;
}

export function toScene(project: Project, lines: LyricLine[]): Scene {
  const { images, text, lyrics } = project;
  const items = text.items.map((item) => ({ ...item, content: item.content.replaceAll('{title}', project.title).trim() }));
  return {
    background: project.background,
    effect: project.effect,
    effectOpacity: project.effect_opacity,
    visualizer: project.visualizer,
    images: images.enabled ? images : null,
    text: text.enabled ? { ...text, items } : null,
    lyrics: lyrics.enabled && lines.length ? { lines, offset: lyrics.offset, fade: lyrics.fade, style: lyrics.style } : null,
  };
}

/** Only the effect above a picture, as the effect measurement needs it. */
export function effectScene(effect: Effect | null): Scene {
  return {
    background: { clips: [], transition: 0, fit: 'cover', brightness: 0.75, color: '#000000' },
    effect,
    effectOpacity: 1,
    visualizer: {
      enabled: false, style: 'bars', color: '#ffffff', color_end: '#ffffff',
      opacity: 0, x: 0, y: 0, width: 1, height: 1, thickness: 1, gain: 1,
    },
    images: null,
    text: null,
    lyrics: null,
  };
}

/** Lets a project without a song show its picture and texts. */
export function silentSong(fps: number): { info: SongInfo; analysis: Float32Array } {
  const layout = {
    stride: 6 + 64 + 128,
    scalars: ['level', 'bass', 'mid', 'treble', 'onset', 'beat'],
    spectrum: 64,
    waveform: 128,
  };
  const info = { duration: 1 / fps, fps, frameCount: 1, layout };
  return { info, analysis: new Float32Array(layout.stride) };
}
