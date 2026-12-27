import { Overlay } from './overlay';
import type { TextStyle } from './project';

/** Name under which a font is registered in the worker. */
export const fontName = (path: string) => `project:${path}`;

export interface TextBlock {
  content: string;
  style: TextStyle;
}

/** Texts in front of the picture. */
export class TextOverlay extends Overlay {
  draw(blocks: TextBlock[]): void {
    this.redraw(blocks, (context, width, height) => {
      for (const { content, style } of blocks) if (content) drawText(context, content, style, width, height);
    });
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
