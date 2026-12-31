import { api } from './api';
import { castShadow, Overlay, type Context } from './overlay';
import type { ImageItem } from './project';

/** Images in front of the effect. */
export class ImageOverlay extends Overlay {
  private readonly bitmaps = new Map<string, ImageBitmap>();

  /** Loads what is new and forgets what is no longer used. Returns what is wrong with unreadable files. */
  async load(paths: string[], urlOf: (path: string) => string): Promise<string[]> {
    const wanted = new Set(paths);
    for (const [path, bitmap] of this.bitmaps) {
      if (wanted.has(path)) continue;
      this.bitmaps.delete(path);
      bitmap.close();
    }
    const missing = [...wanted].filter((path) => !this.bitmaps.has(path));
    const results = await Promise.allSettled(missing.map(async (path) => {
      this.bitmaps.set(path, await createImageBitmap(new Blob([await api.bytes(urlOf(path))])));
    }));
    if (missing.length) this.invalidate();
    return missing.filter((_, i) => results[i].status === 'rejected')
      .map((path) => `The image “${path.replace('assets/', '')}” is not readable.`);
  }

  draw(items: ImageItem[]): void {
    this.redraw(items, (context, width, height) => {
      context.imageSmoothingQuality = 'high';
      for (const item of items) {
        const bitmap = this.bitmaps.get(item.src);
        if (!bitmap) continue;
        if (item.opacity === 1 || item.shadow_opacity === 0) {
          drawImage(context, bitmap, item, width, height);
          continue;
        }
        // Finished apart, else the shadow would shine through the image.
        const group = this.apart('group', (single) => {
          single.imageSmoothingQuality = 'high';
          drawImage(single, bitmap, { ...item, opacity: 1 }, width, height);
        });
        context.globalAlpha = item.opacity;
        context.drawImage(group, 0, 0);
        context.globalAlpha = 1;
      }
    });
  }
}

function drawImage(
  context: Context, bitmap: ImageBitmap, item: ImageItem, width: number, height: number,
): void {
  const scale = ((item.size / 100) * Math.min(width, height)) / Math.max(bitmap.width, bitmap.height);
  const [w, h] = [bitmap.width * scale, bitmap.height * scale];
  context.save();
  context.globalAlpha = item.opacity;
  context.translate(item.x * width, item.y * height);
  context.rotate((item.rotation * Math.PI) / 180);
  const shorter = Math.min(w, h);
  if (item.shadow_opacity > 0) {
    castShadow(context, item, shorter);
    // The corners are cut before, because a clipped image has no shadow.
    context.drawImage(item.corners > 0 ? cutCorners(bitmap, item.corners) : bitmap, -w / 2, -h / 2, w, h);
    context.restore();
    return;
  }
  if (item.corners > 0) {
    context.beginPath();
    context.roundRect(-w / 2, -h / 2, w, h, (item.corners / 100) * shorter);
    context.clip();
  }
  context.drawImage(bitmap, -w / 2, -h / 2, w, h);
  context.restore();
}

function cutCorners(bitmap: ImageBitmap, corners: number): OffscreenCanvas {
  const { width, height } = bitmap;
  const context = new OffscreenCanvas(width, height).getContext('2d')!;
  context.roundRect(0, 0, width, height, (corners / 100) * Math.min(width, height));
  context.clip();
  context.drawImage(bitmap, 0, 0);
  return context.canvas;
}
