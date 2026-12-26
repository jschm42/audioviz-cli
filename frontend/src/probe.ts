/** Worker that runs one effect with the real renderer and measures it. */
import { AnalysisTrack, AUDIO_SOURCES, type SongInfo } from './analysis';
import type { Effect } from './effects';
import { pictureTexture } from './background';
import { effectScene } from './project';
import { StudioRenderer } from './renderer';

export interface ProbeRequest {
  effect: Effect;
  info: SongInfo;
  analysis: Float32Array;
  cover: ImageBitmap;
}

export interface ProbeReport {
  /** Sentences for the model and the report; empty if nothing looks wrong. */
  findings: string[];
  metrics: Record<string, number>;
  /** Caption and base64 JPEG. */
  stills: [string, string][];
  gpu: string;
}

export type ProbeAnswer = { report: ProbeReport } | { error: string };

const WIDTH = 640;
const HEIGHT = 360;
const TIMED_FRAMES = 30;
const FLASH_SECONDS = 10;
const GRID = 4;
/** Share of pixels that has to differ before a change counts as visible. */
const VISIBLE_SHARE = 0.005;

const answer = (message: ProbeAnswer) => self.postMessage(message);

self.onmessage = async ({ data }: MessageEvent<ProbeRequest>) => {
  try {
    answer({ report: await probe(data) });
  } catch (error) {
    answer({ error: error instanceof Error ? error.message : String(error) });
  }
};

async function probe({ effect, info, analysis, cover }: ProbeRequest): Promise<ProbeReport> {
  const open = (width: number, height: number, data: Float32Array) => {
    const canvas = new OffscreenCanvas(width, height);
    canvas.addEventListener('webglcontextlost', () =>
      answer({ error: 'The graphics driver stopped the shader because it took too long.' }),
    );
    const track = new AnalysisTrack(info, data);
    const renderer = new StudioRenderer({ canvas, width, height, track });
    renderer.setBackground([{ texture: pictureTexture(cover), width: cover.width, height: cover.height }], 1);
    return { canvas, renderer };
  };
  const moments = pickMoments(info, analysis);
  const small = open(WIDTH, HEIGHT, analysis);
  small.renderer.setScene(effectScene(null));
  small.renderer.renderFrame(0);
  const background = small.renderer.readPixels();
  const compileStart = performance.now();
  small.renderer.setScene(effectScene(effect));
  small.renderer.finish();
  const compileMs = performance.now() - compileStart;

  // Speed comes first: a very slow shader would take minutes in the steps below.
  const ms = measureSpeed(open(1920, 1080, analysis).renderer, effect, moments.loud);

  const stills: [string, string][] = [];
  const pictures: Uint8Array[] = [];
  const captions = { quiet: 'Quiet passage', loud: 'Loud passage', beat: 'On a beat' };
  for (const [name, frame] of Object.entries(moments)) {
    small.renderer.renderFrame(frame);
    pictures.push(small.renderer.readPixels());
    small.renderer.renderFrame(frame);
    const blob = await small.canvas.convertToBlob({ type: 'image/jpeg', quality: 0.85 });
    const caption = captions[name as keyof typeof captions];
    stills.push([`${caption}, ${(frame / info.fps).toFixed(1)} s`, await toBase64(blob)]);
  }

  const muted = open(WIDTH, HEIGHT, new Float32Array(analysis.length)).renderer;
  muted.setScene(effectScene(effect));
  const reacts = Math.max(
    ...Object.values(moments).map((frame, i) => {
      muted.renderFrame(frame);
      return changedShare(pictures[i], muted.readPixels());
    }),
  );
  const motion = measureMotion(small.renderer, moments.loud, info.fps);
  const visible = Math.max(...pictures.map((picture) => changedShare(picture, background)));
  const contrast = Math.max(...pictures.map(brightnessSpread));
  const flashes = measureFlashes(small.renderer, moments.loud, info);

  const findings: string[] = [];
  if (visible < VISIBLE_SHARE) findings.push('Nothing of the effect is visible above the cover.');
  if (contrast < 4) findings.push('The picture is almost a single color.');
  if (motion < VISIBLE_SHARE) findings.push('Nothing moves in a loud passage.');
  if (reacts < VISIBLE_SHARE) findings.push('The picture looks the same with and without music.');
  if (ms > 16) findings.push(`One 1920x1080 frame takes ${ms.toFixed(0)} ms, the limit is 16 ms.`);
  if (flashes > 3) findings.push(`A large area flashes ${flashes} times per second, the limit is 3.`);
  return {
    findings,
    metrics: { ms, compileMs, visible, contrast, motion, reacts, flashes },
    stills,
    gpu: small.renderer.gpuName(),
  };
}

function pickMoments(info: SongInfo, analysis: Float32Array) {
  const { stride } = info.layout;
  const value = (frame: number, name: (typeof AUDIO_SOURCES)[number]) =>
    analysis[frame * stride + AUDIO_SOURCES.indexOf(name)];
  let [quiet, loud, beat] = [0, 0, -1];
  let [least, most] = [Infinity, -1];
  // Loudness averaged over one second; the edges of a song are often silent.
  const margin = Math.min(3 * info.fps, Math.floor(info.frameCount / 4));
  for (let frame = margin; frame + info.fps < info.frameCount - margin; frame += info.fps / 2) {
    let sum = 0;
    for (let i = 0; i < info.fps; i++) sum += value(frame + i, 'level');
    if (sum > most) [most, loud] = [sum, frame];
    if (sum < least && sum > 0.02 * info.fps) [least, quiet] = [sum, frame];
  }
  for (let i = 0; i < info.frameCount && beat < 0; i++) {
    const frame = (Math.floor(info.frameCount / 2) + i) % info.frameCount;
    if (value(frame, 'beat') === 1) beat = frame;
  }
  return { quiet, loud, beat: beat < 0 ? loud : beat };
}

function measureSpeed(renderer: StudioRenderer, effect: Effect, from: number): number {
  // Without history the renderer skips the lead-in; the cost per frame is the same.
  renderer.setScene(effectScene({ ...effect, historySeconds: 0 }));
  const run = (first: number, count: number) => {
    const started = performance.now();
    for (let i = 0; i < count; i++) renderer.renderFrame(first + i);
    renderer.finish();
    return (performance.now() - started) / count;
  };
  run(from, 2);
  const rough = run(from + 2, 2);
  if (rough > 150) throw new Error(`One 1920x1080 frame takes ${rough.toFixed(0)} ms; the limit is 16 ms.`);
  return run(from + 4, TIMED_FRAMES);
}

function measureMotion(renderer: StudioRenderer, frame: number, fps: number): number {
  renderer.renderFrame(frame);
  const before = renderer.readPixels();
  // Not a round time, so that a loop of one second is not mistaken for a still picture.
  renderer.renderFrame(frame + Math.round(fps * 0.77));
  return changedShare(before, renderer.readPixels());
}

/** Share of pixels where a colour channel differs by more than 8 of 255. */
function changedShare(a: Uint8Array, b: Uint8Array): number {
  let changed = 0;
  for (let i = 0; i < a.length; i += 4) {
    const difference = Math.max(Math.abs(a[i] - b[i]), Math.abs(a[i + 1] - b[i + 1]), Math.abs(a[i + 2] - b[i + 2]));
    if (difference > 8) changed++;
  }
  return changed / (a.length / 4);
}

function brightnessSpread(pixels: Uint8Array): number {
  let [sum, squares] = [0, 0];
  for (let i = 0; i < pixels.length; i += 4) {
    const luma = 0.2126 * pixels[i] + 0.7152 * pixels[i + 1] + 0.0722 * pixels[i + 2];
    sum += luma;
    squares += luma * luma;
  }
  const count = pixels.length / 4;
  return Math.sqrt(Math.max(0, squares / count - (sum / count) ** 2));
}

const LINEAR = Float32Array.from({ length: 256 }, (_, i) =>
  i <= 10 ? i / 3294.6 : ((i / 255 + 0.055) / 1.055) ** 2.4,
);

/**
 * Most flashes within one second that cover at least a quarter of the picture, after WCAG 2.3.1:
 * a flash is a pair of opposite luminance changes of 10 % or more with the darker side below 80 %.
 */
function measureFlashes(renderer: StudioRenderer, center: number, info: SongInfo): number {
  const count = Math.min(FLASH_SECONDS * info.fps, info.frameCount);
  const first = Math.max(0, Math.min(center, info.frameCount - count));
  const cells = Array.from({ length: GRID * GRID }, () => new Float32Array(count));
  for (let i = 0; i < count; i++) {
    renderer.renderFrame(first + i);
    const pixels = renderer.readPixels();
    // Every fourth pixel in each direction is plenty for an average.
    for (let y = 0; y < HEIGHT; y += 4) {
      const row = Math.floor((y * GRID) / HEIGHT) * GRID;
      for (let x = 0; x < WIDTH; x += 4) {
        const at = (y * WIDTH + x) * 4;
        cells[row + Math.floor((x * GRID) / WIDTH)][i] +=
          0.2126 * LINEAR[pixels[at]] + 0.7152 * LINEAR[pixels[at + 1]] + 0.0722 * LINEAR[pixels[at + 2]];
      }
    }
  }
  const samples = (WIDTH * HEIGHT) / 16 / cells.length;
  const changes = cells.map((cell) => opposingChanges(cell.map((sum) => sum / samples)));
  let worst = 0;
  for (let from = 0; from + info.fps <= count; from++) {
    const flashes = changes.map((at) => Math.floor(at.filter((i) => i >= from && i < from + info.fps).length / 2));
    flashes.sort((a, b) => b - a);
    worst = Math.max(worst, flashes[cells.length / 4 - 1]);
  }
  return worst;
}

function opposingChanges(luminance: Float32Array): number[] {
  const found: number[] = [];
  let [low, high] = [luminance[0], luminance[0]];
  let direction = 0;
  luminance.forEach((value, i) => {
    low = Math.min(low, value);
    high = Math.max(high, value);
    if (direction <= 0 && value - low >= 0.1 && low < 0.8) {
      found.push(i);
      [direction, high] = [1, value];
    } else if (direction >= 0 && high - value >= 0.1 && value < 0.8) {
      found.push(i);
      [direction, low] = [-1, value];
    }
  });
  return found;
}

async function toBase64(blob: Blob): Promise<string> {
  const bytes = new Uint8Array(await blob.arrayBuffer());
  let binary = '';
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary);
}
