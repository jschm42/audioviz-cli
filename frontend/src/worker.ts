import { AnalysisTrack, type SongInfo } from './analysis';
import { fileUrl } from './api';
import { Background } from './background';
import { exportVideo, type ExportResult } from './export';
import type { Scene } from './project';
import { StudioRenderer } from './renderer';
import { fontName } from './text';

export type ToWorker =
  | { type: 'init'; projectId: string; canvas: OffscreenCanvas; info: SongInfo; analysis: Float32Array }
  | { type: 'font'; path: string; data: ArrayBuffer; weight?: string }
  | { type: 'scene'; scene: Scene }
  | { type: 'frame'; frame: number }
  | { type: 'snapshot' }
  | { type: 'export'; projectId: string; bitrate: number }
  | { type: 'cancel' };

export type FromWorker =
  | { type: 'scene' }
  | { type: 'progress'; frame: number }
  | { type: 'snapshot'; blob: Blob }
  | { type: 'exported'; result: ExportResult }
  | { type: 'cancelled' }
  | { type: 'error'; message: string };

let renderer: StudioRenderer | null = null;
let background: Background;
let canvas: OffscreenCanvas;
let urlOf: (path: string) => string;
let track: AnalysisTrack;
let cancelled = false;
let wantedFrame = 0;
let drawing = false;

const send = (message: FromWorker) => self.postMessage(message);

// One message after the other, because loading a font takes time.
let queue: Promise<void> = Promise.resolve();
self.onmessage = ({ data }: MessageEvent<ToWorker>) => {
  if (data.type === 'cancel') {
    cancelled = true;
    return;
  }
  if (data.type === 'frame') {
    wantedFrame = data.frame;
    requestDraw();
    return;
  }
  enqueue(() => handle(data));
};

function enqueue(work: () => Promise<void>): void {
  queue = queue.then(work).catch((error: unknown) => {
    if (cancelled) send({ type: 'cancelled' });
    else send({ type: 'error', message: error instanceof Error ? error.message : String(error) });
  });
}

function requestDraw(): void {
  if (drawing) return;
  drawing = true;
  enqueue(async () => {
    // Lets waiting messages in: while scrubbing, only the newest position is worth drawing.
    await new Promise((resolve) => setTimeout(resolve));
    drawing = false;
    await draw();
  });
}

async function draw(): Promise<void> {
  const frame = wantedFrame;
  try {
    await background.show(frame / track.info.fps);
  } finally {
    renderer?.renderFrame(frame);
  }
}

async function handle(message: Exclude<ToWorker, { type: 'frame' | 'cancel' }>): Promise<void> {
  if (message.type === 'init') {
    canvas = message.canvas;
    urlOf = (path) => fileUrl(message.projectId, path);
    track = new AnalysisTrack(message.info, message.analysis);
    canvas.addEventListener('webglcontextlost', (event) => {
      event.preventDefault();
      renderer = null;
      send({ type: 'error', message: 'The graphics card stopped the effect. Choose another effect and reload the page.' });
    });
    renderer = new StudioRenderer({ canvas, width: canvas.width, height: canvas.height, track });
    background = new Background(renderer, canvas, urlOf);
    return;
  }
  if (!renderer) return;
  switch (message.type) {
    case 'font': {
      const font = new FontFace(fontName(message.path), message.data, message.weight ? { weight: message.weight } : {});
      try {
        await font.load();
      } catch {
        throw new Error('The font file is not readable. Please choose another font.');
      }
      (self as unknown as { fonts: FontFaceSet }).fonts.add(font);
      renderer.fontsChanged();
      break;
    }
    case 'scene': {
      const { background: { clips, transition }, images } = message.scene;
      const problems = await background.setClips(clips, transition);
      problems.push(...await renderer.images.load(images?.items.map((item) => item.src) ?? [], urlOf));
      try {
        renderer.setScene(message.scene);
        send({ type: 'scene' });
        if (problems.length) send({ type: 'error', message: problems.join('\n') });
      } finally {
        requestDraw();
      }
      break;
    }
    case 'snapshot': {
      await draw();
      const scale = Math.min(1, 480 / Math.max(canvas.width, canvas.height));
      const small = new OffscreenCanvas(Math.round(canvas.width * scale), Math.round(canvas.height * scale));
      small.getContext('2d')!.drawImage(canvas, 0, 0, small.width, small.height);
      send({ type: 'snapshot', blob: await small.convertToBlob({ type: 'image/jpeg', quality: 0.8 }) });
      break;
    }
    case 'export': {
      const { projectId, bitrate } = message;
      const options = { projectId, bitrate, frameCount: track.frameCount, fps: track.info.fps };
      const result = await exportVideo(renderer, background, canvas, options, (frame) => {
        if (cancelled) throw new Error('cancelled');
        if (!renderer) throw new Error('The graphics card stopped the export.');
        send({ type: 'progress', frame });
      });
      send({ type: 'exported', result });
    }
  }
}
