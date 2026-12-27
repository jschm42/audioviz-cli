import type { AudioSource } from '../analysis';
import aurora from './aurora.frag?raw';
import fireflies from './fireflies.frag?raw';
import inkFlow from './ink-flow.frag?raw';
import kaleidoscope from './kaleidoscope.frag?raw';
import lavaLamp from './lava-lamp.frag?raw';
import lightRibbons from './light-ribbons.frag?raw';
import liquidGold from './liquid-gold.frag?raw';
import neonGrid from './neon-grid.frag?raw';
import neonRain from './neon-rain.frag?raw';
import ringTunnel from './ring-tunnel.frag?raw';
import spectrumRing from './spectrum-ring.frag?raw';
import starFlight from './star-flight.frag?raw';
import syncTest from './sync-test.frag?raw';
import tapeGlitch from './tape-glitch.frag?raw';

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
  {
    id: 'aurora',
    name: 'Northern lights',
    type: 'fullscreen',
    blend: 'screen',
    historySeconds: 0,
    palette: ['#020617', '#34d399', '#22d3ee', '#a855f7', '#e0f2fe'],
    params: {
      height: { label: 'Height', min: 0.05, max: 0.6, value: 0.2, mod: { source: 'level', amount: 0.2 } },
      glow: { label: 'Glow', min: 0, max: 1.5, value: 0.45, mod: { source: 'bass', amount: 0.6 } },
      speed: { label: 'Speed', min: 0, max: 3, value: 1 },
    },
    shader: aurora,
  },
  {
    id: 'star-flight',
    name: 'Star flight',
    type: 'fullscreen',
    blend: 'screen',
    historySeconds: 0,
    palette: ['#000000', '#60a5fa', '#c4b5fd', '#be185d', '#ffffff'],
    params: {
      speed: { label: 'Speed', min: 0, max: 4, value: 1.2 },
      streak: { label: 'Streaks', min: 0, max: 1, value: 0.1, mod: { source: 'beat', amount: 0.7 } },
      nebula: { label: 'Nebula', min: 0, max: 1.5, value: 0.35, mod: { source: 'bass', amount: 0.7 } },
    },
    shader: starFlight,
  },
  {
    id: 'ring-tunnel',
    name: 'Ring tunnel',
    type: 'fullscreen',
    blend: 'normal',
    historySeconds: 0,
    palette: ['#05030f', '#f43f5e', '#38bdf8', '#a3e635', '#fef3c7'],
    params: {
      speed: { label: 'Speed', min: 0, max: 4, value: 1.1 },
      twist: { label: 'Twist', min: -3, max: 3, value: 0.8 },
      glow: { label: 'Glow', min: 0, max: 1.2, value: 0.1, mod: { source: 'beat', amount: 0.6 } },
    },
    shader: ringTunnel,
  },
  {
    id: 'neon-grid',
    name: 'Neon grid',
    type: 'fullscreen',
    blend: 'normal',
    historySeconds: 0,
    palette: ['#0a0320', '#ff2d95', '#22d3ee', '#7c3aed', '#ffd319'],
    params: {
      speed: { label: 'Speed', min: 0, max: 4, value: 1 },
      sun: { label: 'Sun', min: 0, max: 1, value: 0.2, mod: { source: 'bass', amount: 0.7 } },
      mountains: { label: 'Mountains', min: 0, max: 1.5, value: 1 },
    },
    shader: neonGrid,
  },
  {
    id: 'kaleidoscope',
    name: 'Kaleidoscope',
    type: 'fullscreen',
    blend: 'normal',
    historySeconds: 0,
    palette: ['#1a0b1e', '#f97316', '#14b8a6', '#b45309', '#fff7ed'],
    params: {
      mirrors: { label: 'Mirrors', min: 3, max: 16, value: 8 },
      zoom: { label: 'Zoom', min: 0, max: 1, value: 0.25, mod: { source: 'bass', amount: 0.4 } },
      picture: { label: 'Background picture', min: 0, max: 1, value: 0.6 },
    },
    shader: kaleidoscope,
  },
  {
    id: 'liquid-gold',
    name: 'Liquid gold',
    type: 'fullscreen',
    blend: 'normal',
    historySeconds: 0,
    palette: ['#1c0f02', '#a16207', '#fbbf24', '#ea580c', '#fff7d6'],
    params: {
      waves: { label: 'Waves', min: 0, max: 2, value: 0.4, mod: { source: 'bass', amount: 0.8 } },
      shine: { label: 'Shine', min: 0, max: 1.5, value: 0.35, mod: { source: 'treble', amount: 0.8 } },
      scale: { label: 'Scale', min: 1, max: 6, value: 2.4 },
    },
    shader: liquidGold,
  },
  {
    id: 'lava-lamp',
    name: 'Lava lamp',
    type: 'fullscreen',
    blend: 'normal',
    historySeconds: 0,
    palette: ['#1e1b4b', '#fb7185', '#fdba74', '#7c3aed', '#fff1f2'],
    params: {
      size: { label: 'Size', min: 0, max: 1.5, value: 0.45, mod: { source: 'bass', amount: 0.25 } },
      speed: { label: 'Speed', min: 0, max: 5, value: 1.5 },
      softness: { label: 'Softness', min: 0, max: 1, value: 0.12 },
    },
    shader: lavaLamp,
  },
  {
    id: 'fireflies',
    name: 'Fireflies',
    type: 'fullscreen',
    blend: 'screen',
    historySeconds: 0,
    palette: ['#04110a', '#fde047', '#a3e635', '#fb923c', '#fefce8'],
    params: {
      glow: { label: 'Glow', min: 0, max: 1.5, value: 0.45, mod: { source: 'level', amount: 0.6 } },
      size: { label: 'Size', min: 0, max: 1.5, value: 0.4, mod: { source: 'beat', amount: 0.25 } },
      wander: { label: 'Movement', min: 0, max: 2, value: 1 },
    },
    shader: fireflies,
  },
  {
    id: 'tape-glitch',
    name: 'Tape glitch',
    type: 'fullscreen',
    blend: 'normal',
    historySeconds: 0,
    palette: ['#0b0b12', '#ef4444', '#22d3ee', '#facc15', '#ffffff'],
    params: {
      tear: { label: 'Tearing', min: 0, max: 1, value: 0.12, mod: { source: 'beat', amount: 0.75 } },
      split: { label: 'Color split', min: 0, max: 1, value: 0.15, mod: { source: 'bass', amount: 0.6 } },
      lines: { label: 'Scan lines', min: 0, max: 1, value: 0.5 },
    },
    shader: tapeGlitch,
  },
  {
    id: 'light-ribbons',
    name: 'Light ribbons',
    type: 'fullscreen',
    blend: 'screen',
    historySeconds: 0,
    palette: ['#000000', '#6366f1', '#ec4899', '#f59e0b', '#ffffff'],
    params: {
      swing: { label: 'Swing', min: 0, max: 2, value: 0.6, mod: { source: 'level', amount: 0.8 } },
      width: { label: 'Width', min: 0, max: 1.5, value: 0.6 },
      glow: { label: 'Glow', min: 0, max: 1.2, value: 0.3, mod: { source: 'bass', amount: 0.6 } },
    },
    shader: lightRibbons,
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
