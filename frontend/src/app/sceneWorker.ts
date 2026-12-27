import type { SongInfo } from '../analysis';
import { api } from '../api';
import type { ExportOptions, ExportResult } from '../export';
import { fontSource } from '../fonts';
import { toScene, type LyricLine, type Project } from '../project';
import type { FromWorker, ToWorker } from '../worker';
import { messageOf } from './useAction';

export interface Song {
  info: SongInfo;
  analysis: Float32Array;
}

/** Talks to the worker that draws; loads fonts before they are needed. */
export class SceneWorker {
  private readonly worker: Worker;
  private readonly fonts = new Set<string>();
  private wanted: { project: Project; lines: LyricLine[] } | null = null;
  private busy: Promise<void> | null = null;
  private frame = 0;
  private closed = false;

  constructor(
    private readonly projectId: string,
    canvas: OffscreenCanvas,
    { info, analysis }: Song,
    private readonly onMessage: (message: FromWorker) => void,
  ) {
    this.worker = new Worker(new URL('../worker.ts', import.meta.url), { type: 'module' });
    this.worker.onmessage = ({ data }: MessageEvent<FromWorker>) => onMessage(data);
    this.worker.onerror = (event) =>
      onMessage({ type: 'error', message: event.message || 'The preview could not start.' });
    this.post({ type: 'init', projectId, canvas, info, analysis }, [canvas]);
  }

  /** Resolves when the newest state has been handed over. */
  update(project: Project, lines: LyricLine[]): Promise<void> {
    this.wanted = { project, lines };
    this.busy ??= this.work().finally(() => (this.busy = null));
    return this.busy;
  }

  show(frame: number): void {
    this.frame = frame;
    this.post({ type: 'frame', frame });
  }

  snapshot(): void {
    this.post({ type: 'snapshot' });
  }

  export(options: Omit<ExportOptions, 'projectId' | 'fps'>): void {
    this.post({ type: 'export', options: { ...options, projectId: this.projectId } });
  }

  cancel(): void {
    this.post({ type: 'cancel' });
  }

  close(): void {
    this.closed = true;
    this.worker.terminate();
  }

  private async work(): Promise<void> {
    while (this.wanted && !this.closed) {
      const { project, lines } = this.wanted;
      this.wanted = null;
      await this.loadFonts(project);
      this.post({ type: 'scene', scene: toScene(project, lines) });
      this.post({ type: 'frame', frame: this.frame });
    }
  }

  private async loadFonts(project: Project): Promise<void> {
    for (const { font: path } of [...project.text.items.map((item) => item.style), project.lyrics.style]) {
      if (!path || this.fonts.has(path)) continue;
      this.fonts.add(path);
      try {
        const { url, weight } = fontSource(this.projectId, path);
        const data = await api.bytes(url);
        this.post({ type: 'font', path, data, weight }, [data]);
      } catch (error) {
        this.onMessage({ type: 'error', message: messageOf(error) });
      }
    }
  }

  private post(message: ToWorker, transfer: Transferable[] = []): void {
    if (!this.closed) this.worker.postMessage(message, transfer);
  }
}

/** One video to export: its size and which frames of the song it shows. */
export type ExportPart = Pick<ExportOptions, 'first' | 'count' | 'short'> & { width: number; height: number };

/** Renders a part of the project or all of it; `onCancel` receives a function that stops it. */
export function exportProject(
  projectId: string, project: Project, lines: LyricLine[], song: Song, { width, height, ...frames }: ExportPart,
  onProgress: (frame: number) => void, onCancel: (cancel: () => void) => void,
): Promise<ExportResult | null> {
  return new Promise((resolve, reject) => {
    const worker = new SceneWorker(projectId, new OffscreenCanvas(width, height), song, (message) => {
      if (message.type === 'progress') onProgress(message.frame);
      else if (message.type === 'exported') finish(() => resolve(message.result));
      else if (message.type === 'cancelled') finish(() => resolve(null));
      else if (message.type === 'error') finish(() => reject(new Error(message.message)));
    });
    const finish = (settle: () => void) => {
      worker.close();
      settle();
    };
    // The worker stops by itself so that the server can delete the partial file.
    onCancel(() => worker.cancel());
    worker.update(project, lines).then(() => worker.export({ ...frames, bitrate: project.export.video_mbit * 1e6 }), reject);
  });
}
