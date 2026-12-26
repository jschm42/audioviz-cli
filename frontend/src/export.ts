import { CanvasSource, Mp4OutputFormat, Output, Quality, StreamTarget, type StreamTargetChunk } from 'mediabunny';
import { errorMessage } from './api';
import type { Background } from './background';
import type { StudioRenderer } from './renderer';

const STALL_TIMEOUT_MS = 30_000;

export interface ExportOptions {
  projectId: string;
  frameCount: number;
  fps: number;
  bitrate: number;
}

export interface ExportResult {
  name: string;
  path: string;
  bytes: number;
  frames: number;
  seconds: number;
}

/** Renders every frame, uploads the video in pieces and lets the server add the audio. */
export async function exportVideo(
  renderer: StudioRenderer,
  background: Background,
  canvas: OffscreenCanvas,
  { projectId, frameCount, fps, bitrate }: ExportOptions,
  onProgress: (frame: number) => void,
): Promise<ExportResult> {
  const started = performance.now();
  const { id } = await request<{ id: string }>(`/api/projects/${projectId}/exports`, { method: 'POST' });
  try {
    const upload = new WritableStream<StreamTargetChunk>({
      async write({ data, position }) {
        await request(`/api/exports/${id}/chunk?position=${position}`, { method: 'PUT', body: data });
      },
    });
    const output = new Output({
      format: new Mp4OutputFormat({ fastStart: false }),
      target: new StreamTarget(upload, { chunked: true, chunkSize: 8 * 1024 * 1024 }),
    });
    const source = new CanvasSource(canvas, {
      codec: 'avc',
      quality: new Quality({ bitrate }),
      keyFrameInterval: 2,
      // Hardware encoders can report support and then never return a frame
      // (seen in Chrome 159 with an AMD RX 9060 XT).
      hardwareAcceleration: 'prefer-software',
    });
    output.addVideoTrack(source, { frameRate: fps });
    await output.start();
    for (let frame = 0; frame < frameCount; frame++) {
      await withTimeout(background.show(frame / fps), `Ein Hintergrundvideo lässt sich nicht weiter lesen (Bild ${frame})`);
      renderer.renderFrame(frame);
      // Waits while the encoder or the upload is busy.
      await withTimeout(source.add(frame / fps, 1 / fps), `Der Video-Encoder reagiert nicht (Bild ${frame})`);
      if (frame % 15 === 0) onProgress(frame);
    }
    await output.finalize();
    onProgress(frameCount);
    const result = await request<{ name: string; path: string; bytes: number }>(`/api/exports/${id}/finish`, { method: 'POST' });
    return { ...result, frames: frameCount, seconds: (performance.now() - started) / 1000 };
  } catch (error) {
    await fetch(`/api/exports/${id}`, { method: 'DELETE' }).catch(() => undefined);
    throw error;
  }
}

async function withTimeout<T>(work: Promise<T>, message: string): Promise<T> {
  let timer: ReturnType<typeof setTimeout> | undefined;
  const stalled = new Promise<never>((_, reject) => {
    timer = setTimeout(() => reject(new Error(message)), STALL_TIMEOUT_MS);
  });
  try {
    return await Promise.race([work, stalled]);
  } finally {
    clearTimeout(timer);
  }
}

async function request<T>(url: string, init: RequestInit): Promise<T> {
  const response = await fetch(url, init);
  if (!response.ok) throw new Error(await errorMessage(response));
  return response.json() as Promise<T>;
}
