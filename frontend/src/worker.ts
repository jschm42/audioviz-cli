import { AnalysisTrack, type SongInfo } from './analysis';
import { exportVideo, type ExportResult } from './export';
import type { Scene } from './project';
import { StudioRenderer } from './renderer';
import { fontName } from './text';

export type ToWorker =
  | { type: 'init'; canvas: OffscreenCanvas; info: SongInfo; analysis: Float32Array }
  | { type: 'image'; bitmap: ImageBitmap | null }
  | { type: 'font'; path: string; data: ArrayBuffer }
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
let canvas: OffscreenCanvas;
let track: AnalysisTrack;
let cancelled = false;
let pendingFrame = -1;
let shownFrame = 0;

const send = (message: FromWorker) => self.postMessage(message);

// One message after the other, because loading a font takes time.
let queue: Promise<void> = Promise.resolve();
self.onmessage = ({ data }: MessageEvent<ToWorker>) => {
  if (data.type === 'cancel') {
    cancelled = true;
    return;
  }
  queue = queue.then(() => handle(data)).catch((error: unknown) => {
    if (cancelled) send({ type: 'cancelled' });
    else send({ type: 'error', message: error instanceof Error ? error.message : String(error) });
  });
};

async function handle(message: ToWorker): Promise<void> {
  if (message.type === 'init') {
    canvas = message.canvas;
    track = new AnalysisTrack(message.info, message.analysis);
    canvas.addEventListener('webglcontextlost', (event) => {
      event.preventDefault();
      renderer = null;
      send({ type: 'error', message: 'Die Grafikkarte hat den Effekt abgebrochen. Wähle einen anderen Effekt und lade die Seite neu.' });
    });
    renderer = new StudioRenderer({ canvas, width: canvas.width, height: canvas.height, track });
    return;
  }
  if (!renderer) return;
  switch (message.type) {
    case 'image':
      renderer.setImage(message.bitmap);
      break;
    case 'font': {
      const font = new FontFace(fontName(message.path), message.data);
      try {
        await font.load();
      } catch {
        throw new Error('Die Schriftdatei ist nicht lesbar. Bitte eine andere Schrift wählen.');
      }
      (self as unknown as { fonts: FontFaceSet }).fonts.add(font);
      renderer.fontsChanged();
      break;
    }
    case 'scene':
      renderer.setScene(message.scene);
      send({ type: 'scene' });
      break;
    case 'frame':
      // While scrubbing, only the newest position is worth drawing.
      if (pendingFrame < 0) {
        setTimeout(() => {
          shownFrame = pendingFrame;
          renderer?.renderFrame(pendingFrame);
          pendingFrame = -1;
        });
      }
      pendingFrame = message.frame;
      break;
    case 'snapshot': {
      renderer.renderFrame(shownFrame);
      const scale = Math.min(1, 480 / Math.max(canvas.width, canvas.height));
      const small = new OffscreenCanvas(Math.round(canvas.width * scale), Math.round(canvas.height * scale));
      small.getContext('2d')!.drawImage(canvas, 0, 0, small.width, small.height);
      send({ type: 'snapshot', blob: await small.convertToBlob({ type: 'image/jpeg', quality: 0.8 }) });
      break;
    }
    case 'export': {
      const { projectId, bitrate } = message;
      const options = { projectId, bitrate, frameCount: track.frameCount, fps: track.info.fps };
      const result = await exportVideo(renderer, canvas, options, (frame) => {
        if (cancelled) throw new Error('cancelled');
        if (!renderer) throw new Error('Die Grafikkarte hat den Export abgebrochen.');
        send({ type: 'progress', frame });
      });
      send({ type: 'exported', result });
    }
  }
}
