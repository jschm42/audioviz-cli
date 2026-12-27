import { CanvasSource, Mp4OutputFormat, Output, Quality, StreamTarget, type StreamTargetChunk } from 'mediabunny';
import { errorMessage } from './api';
import type { Background } from './background';
import type { StudioRenderer } from './renderer';

const STALL_TIMEOUT_MS = 30_000;

export interface ExportOptions {
  projectId: string;
  /** Which frames of the song to draw. */
  first: number;
  count: number;
  /** Number of the Short, or null for the whole song. */
  short: number | null;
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

/** Renders the wanted frames, uploads the video in pieces and lets the server add the audio. */
export async function exportVideo(
  renderer: StudioRenderer,
  background: Background,
  canvas: OffscreenCanvas,
  { projectId, first, count, short, fps, bitrate }: ExportOptions,
  onProgress: (frame: number) => void,
): Promise<ExportResult> {
  const started = performance.now();
  const { id } = await request<{ id: string }>(`/api/projects/${projectId}/exports`, {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ short: short && { number: short, start: first / fps, seconds: count / fps } }),
  });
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
    for (let frame = 0; frame < count; frame++) {
      await withTimeout(background.show((first + frame) / fps), `A background video cannot be read any further (frame ${first + frame})`);
      renderer.renderFrame(first + frame);
      // Waits while the encoder or the upload is busy.
      await withTimeout(source.add(frame / fps, 1 / fps), `The video encoder does not respond (frame ${frame})`);
      if (frame % 15 === 0) onProgress(frame);
    }
    await output.finalize();
    onProgress(count);
    const result = await request<{ name: string; path: string; bytes: number }>(`/api/exports/${id}/finish`, { method: 'POST' });
    return { ...result, frames: count, seconds: (performance.now() - started) / 1000 };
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
