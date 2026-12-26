import * as THREE from 'three';
import type { TextStyle } from './project';

/** Name under which a font of the project is registered in the worker. */
export const fontName = (path: string) => `project:${path}`;

/** A texture of the size of the picture with one block of text on it. */
export class TextTexture {
  readonly texture: THREE.CanvasTexture<OffscreenCanvas>;
  private readonly context: OffscreenCanvasRenderingContext2D;
  private drawn = '';

  constructor(private readonly width: number, private readonly height: number) {
    const canvas = new OffscreenCanvas(width, height);
    this.context = canvas.getContext('2d')!;
    this.texture = new THREE.CanvasTexture(canvas);
    this.texture.minFilter = THREE.LinearFilter;
    this.texture.generateMipmaps = false;
    // Keeps soft shadows from getting bright or dark fringes.
    this.texture.premultiplyAlpha = true;
  }

  draw(text: string, style: TextStyle | null): void {
    const key = text && style ? JSON.stringify([text, style]) : '';
    if (key === this.drawn) return;
    this.drawn = key;
    this.context.clearRect(0, 0, this.width, this.height);
    if (text && style) drawText(this.context, text, style, this.width, this.height);
    this.texture.needsUpdate = true;
  }

  /** Forces the next draw, for example after a font was loaded. */
  invalidate(): void {
    this.drawn = '?';
  }
}

function drawText(
  context: OffscreenCanvasRenderingContext2D, text: string, style: TextStyle, width: number, height: number,
): void {
  const size = (style.size / 100) * Math.min(width, height);
  const family = style.font ? `"${fontName(style.font)}", ` : '';
  context.font = `${style.bold ? 600 : 400} ${size}px ${family}"Segoe UI", system-ui, sans-serif`;
  context.textAlign = style.align;
  context.textBaseline = 'middle';
  context.lineJoin = 'round';

  const rows = text.split('\n').flatMap((row) => wrap(context, row, width * 0.92));
  const rowHeight = size * 1.25;
  const x = style.x * width;
  const top = style.y * height - ((rows.length - 1) * rowHeight) / 2;

  if (style.box) {
    const padding = (style.box_padding / 100) * size;
    const longest = Math.max(...rows.map((row) => context.measureText(row).width));
    const left = style.align === 'left' ? x : style.align === 'right' ? x - longest : x - longest / 2;
    context.fillStyle = withAlpha(style.box_color, style.box_opacity);
    context.fillRect(left - padding, top - size * 0.6 - padding, longest + 2 * padding,
      (rows.length - 1) * rowHeight + size * 1.2 + 2 * padding);
  }

  const border = (style.border_width / 100) * size;
  rows.forEach((row, index) => {
    const y = top + index * rowHeight;
    context.shadowColor = withAlpha(style.shadow_color, style.shadow_opacity);
    context.shadowBlur = (style.shadow_blur / 100) * size;
    context.shadowOffsetX = (style.shadow_x / 100) * size;
    context.shadowOffsetY = (style.shadow_y / 100) * size;
    if (border > 0) {
      context.strokeStyle = style.border_color;
      context.lineWidth = border * 2;
      context.strokeText(row, x, y);
      context.shadowColor = 'transparent';
    }
    context.fillStyle = style.color;
    context.fillText(row, x, y);
    context.shadowColor = 'transparent';
  });
}

function wrap(context: OffscreenCanvasRenderingContext2D, text: string, available: number): string[] {
  const rows: string[] = [];
  let row = '';
  for (const word of text.split(' ')) {
    const longer = row ? `${row} ${word}` : word;
    if (row && context.measureText(longer).width > available) {
      rows.push(row);
      row = word;
    } else {
      row = longer;
    }
  }
  return [...rows, row];
}

function withAlpha(hex: string, alpha: number): string {
  return hex + Math.round(alpha * 255).toString(16).padStart(2, '0');
}
