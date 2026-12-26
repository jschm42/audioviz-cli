import type { AudioSource } from '../analysis';
import inkFlow from './ink-flow.frag?raw';
import neonRain from './neon-rain.frag?raw';
import spectrumRing from './spectrum-ring.frag?raw';
import syncTest from './sync-test.frag?raw';

export interface EffectParam {
  label: string;
  min: number;
  max: number;
  value: number;
  mod?: { source: AudioSource; amount: number };
}

export interface Effect {
  id: string;
  name: string;
  type: 'fullscreen';
  blend: 'normal' | 'screen';
  /** How long u_prev trails stay visible; 0 if the effect ignores u_prev. */
  historySeconds: number;
  palette: string[];
  params: Record<string, EffectParam>;
  shader: string;
}

export const EFFECTS: Effect[] = [
  {
    id: 'neon-rain',
    name: 'Neon rain',
    type: 'fullscreen',
    blend: 'screen',
    historySeconds: 0,
    palette: ['#05010f', '#ff2e88', '#22d3ee', '#8b5cf6', '#ffd166'],
    params: {
      density: { label: 'Density', min: 0, max: 1, value: 0.55 },
      glow: { label: 'Glow', min: 0, max: 2, value: 0.5, mod: { source: 'bass', amount: 0.9 } },
      ripple: { label: 'Puddles', min: 0, max: 1, value: 0.15, mod: { source: 'beat', amount: 0.7 } },
    },
    shader: neonRain,
  },
  {
    id: 'ink-flow',
    name: 'Ink in water',
    type: 'fullscreen',
    blend: 'normal',
    historySeconds: 12,
    palette: ['#0b1026', '#1d4ed8', '#e11d48', '#f59e0b', '#fdf2e9'],
    params: {
      flow: { label: 'Flow', min: 0, max: 2, value: 0.7, mod: { source: 'mid', amount: 0.5 } },
      drop: { label: 'Drops', min: 0, max: 1, value: 0.12, mod: { source: 'beat', amount: 0.75 } },
      fade: { label: 'Fading', min: 0, max: 1, value: 0.3 },
    },
    shader: inkFlow,
  },
  {
    id: 'spectrum-ring',
    name: 'Spectrum ring',
    type: 'fullscreen',
    blend: 'screen',
    historySeconds: 0,
    palette: ['#000000', '#38bdf8', '#a78bfa', '#f472b6', '#ffffff'],
    params: {
      radius: { label: 'Radius', min: 0.1, max: 0.45, value: 0.24, mod: { source: 'bass', amount: 0.05 } },
      height: { label: 'Amplitude', min: 0, max: 0.4, value: 0.18 },
      spin: { label: 'Rotation', min: -1, max: 1, value: 0.15 },
    },
    shader: spectrumRing,
  },
];

/** Flashes on every beat so that exports can be checked for audio/video sync. */
export const SYNC_TEST: Effect = {
  id: 'sync-test',
  name: 'Sync test (flashes)',
  type: 'fullscreen',
  blend: 'normal',
  historySeconds: 0,
  palette: ['#000000', '#000000', '#000000', '#000000', '#ffffff'],
  params: {},
  shader: syncTest,
};
