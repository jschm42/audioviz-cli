import { DEFAULT_VISUALIZER, type Visualizer } from '../project';

type Form = Omit<Visualizer, 'enabled' | 'color' | 'color_mid' | 'color_end' | 'opacity'>;

/** Everything but the colors, so that a preset keeps those of the video. */
const form = (changes: Partial<Form>): Form => {
  const { enabled: _enabled, color: _color, color_mid: _mid, color_end: _end, opacity: _opacity, ...rest } = DEFAULT_VISUALIZER;
  return { ...rest, ...changes };
};

const RING: Partial<Form> = { shape: 'ring', x: 0.5, y: 0.5, order: 'center', rotation: 180 };

export const VISUALIZER_PRESETS: [string, Form][] = [
  ['Classic bars', form({})],
  ['LED meter', form({ bars: 32, thickness: 0.8, segments: 16, height: 0.3, y: 0.75, fall: 0.5, peak_hold: 0.4, gradient: 'up', contrast: 1.5 })],
  ['Round bars', form({ style: 'mirror', bars: 40, thickness: 0.5, roundness: 1, fall: 0.4, order: 'center', contrast: 1.6 })],
  ['Soft hills', form({ style: 'hills', bars: 24, width: 1, height: 0.35, y: 0.825, fall: 0.8, gradient: 'up', contrast: 1.5 })],
  ['Neon wave', form({ style: 'line', width: 1, height: 0.3, y: 0.5, thickness: 0.4, glow: 0.8 })],
  ['Ring of bars', form({ ...RING, bars: 96, thickness: 0.5, roundness: 1, fall: 0.4, pulse: 0.3, contrast: 1.8 })],
  ['Neon ring', form({ ...RING, style: 'curve', bars: 48, radius: 0.22, thickness: 0.4, fall: 0.5, glow: 0.8, spin: 10, pulse: 0.4, contrast: 1.6 })],
  ['Dancing dots', form({ style: 'dots', bars: 48, thickness: 0.6, height: 0.3, y: 0.7, fall: 0.6, gradient: 'loudness', contrast: 1.5 })],
];
