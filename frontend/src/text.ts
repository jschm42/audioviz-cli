import { Overlay } from './overlay';
import type { TextStyle } from './project';
import { poseOf, writtenRows } from './text-animation';

/** Name under which a font is registered in the worker. */
export const fontName = (path: string) => `project:${path}`;

export interface TextBlock {
  content: string;
  style: TextStyle;
  /** 0..1, how far the animation of the text is. */
  appeared: number;
}

type Context = OffscreenCanvasRenderingContext2D;

/** Texts in front of the picture. */
export class TextOverlay extends Overlay {
  private single: Context | null = null;

  draw(blocks: TextBlock[]): void {
    this.redraw(blocks, (context, width, height) => {
      for (const block of blocks) if (block.content) this.drawBlock(context, block, width, height);
    });
  }

  private drawBlock(context: Context, block: TextBlock, width: number, height: number): void {
    const { style, appeared } = block;
    const { shift, scale, alpha } = poseOf(style.animation, appeared);
    const opacity = alpha * style.opacity;
    if (opacity === 1 && scale === 1 && shift === 0) {
      drawText(context, block, width, height);
      return;
    }
    // The text is finished on a canvas of its own, else the outline would shine through the letters.
    const single = this.single ??= new OffscreenCanvas(width, height).getContext('2d')!;
    single.clearRect(0, 0, width, height);
    single.save();
    drawText(single, block, width, height);
    single.restore();
    const [x, y] = [style.x * width, style.y * height];
    context.save();
    context.globalAlpha = opacity;
    context.imageSmoothingQuality = 'high';
    context.translate(x, y + shift * fontSize(style, width, height));
    context.scale(scale, scale);
    context.drawImage(single.canvas, -x, -y);
    context.restore();
  }
}

const fontSize = (style: TextStyle, width: number, height: number) => (style.size / 100) * Math.min(width, height);

function drawText(context: Context, { content, style, appeared }: TextBlock, width: number, height: number): void {
  const size = fontSize(style, width, height);
  const family = style.font ? `"${fontName(style.font)}", ` : '';
  context.font = `${style.bold ? 600 : 400} ${size}px ${family}"Segoe UI", system-ui, sans-serif`;
  context.textAlign = 'left';
  context.textBaseline = 'middle';
  context.lineJoin = 'round';

  const rows = content.split('\n').flatMap((row) => wrap(context, row, width * 0.92));
  const rowHeight = size * 1.25;
  const x = style.x * width;
  const top = style.y * height - ((rows.length - 1) * rowHeight) / 2;

  const before = { left: 0, center: 0.5, right: 1 }[style.align]; // share of a row that is left of x
  const widths = rows.map((row) => context.measureText(row).width);
  const longest = Math.max(...widths);
  const left = x - longest * before;
  const bottom = top + (rows.length - 1) * rowHeight;

  if (style.box) {
    const padding = (style.box_padding / 100) * size;
    context.fillStyle = withAlpha(style.box_color, style.box_opacity);
    context.fillRect(left - padding, top - size * 0.6 - padding, longest + 2 * padding,
      (rows.length - 1) * rowHeight + size * 1.2 + 2 * padding);
  }

  // Every row starts where it will be when it is complete.
  const written = writtenRows(rows, style.animation, appeared)
    .map((row, index) => ({ row, x: x - widths[index] * before, y: top + index * rowHeight }));
  const border = (style.border_width / 100) * size;
  if (style.glow_opacity > 0) drawGlow(context, written, style, size, border, longest + width);
  const fill = fillOf(context, style, { left, right: left + longest, top: top - size / 2, bottom: bottom + size / 2 });

  for (const { row, x, y } of written) {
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
    context.fillStyle = fill;
    context.fillText(row, x, y);
    context.shadowColor = 'transparent';
  }
}

/** One color, or a gradient across all rows. */
function fillOf(
  context: Context, style: TextStyle, area: { left: number; right: number; top: number; bottom: number },
): string | CanvasGradient {
  if (style.gradient === 'none') return style.color;
  const gradient = style.gradient === 'vertical'
    ? context.createLinearGradient(0, area.top, 0, area.bottom)
    : context.createLinearGradient(area.left, 0, area.right, 0);
  gradient.addColorStop(0, style.color);
  gradient.addColorStop(1, style.color_end);
  return gradient;
}

/** Light behind all rows. The letters that cast it are `away` outside the picture, so that only the light is seen. */
function drawGlow(
  context: Context, rows: { row: string; x: number; y: number }[], style: TextStyle, size: number, border: number, away: number,
): void {
  context.save();
  context.shadowColor = withAlpha(style.glow_color, style.glow_opacity);
  context.shadowOffsetX = away;
  context.fillStyle = context.strokeStyle = '#000000';
  context.lineWidth = border * 2;
  // A wide and a narrow light together are brighter near the letters.
  for (const share of [1, 0.4]) {
    context.shadowBlur = (style.glow_size / 100) * size * share;
    for (const { row, x, y } of rows) {
      if (border > 0) context.strokeText(row, x - away, y);
      else context.fillText(row, x - away, y);
    }
  }
  context.restore();
}

function wrap(context: Context, text: string, available: number): string[] {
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
