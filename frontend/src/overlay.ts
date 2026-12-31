import * as THREE from 'three';

export type Context = OffscreenCanvasRenderingContext2D;
export type Paint = (context: Context) => void;

export interface Shadow {
  shadow_color: string;
  shadow_opacity: number;
  shadow_blur: number;
  shadow_x: number;
  shadow_y: number;
}

/** A transparent texture of the size of the picture that is drawn with the 2D canvas. */
export class Overlay {
  readonly texture: THREE.CanvasTexture<OffscreenCanvas>;
  private readonly context: OffscreenCanvasRenderingContext2D;
  private readonly layers = new Map<string, Context>();
  private drawn = '[]';

  constructor(private readonly width: number, private readonly height: number) {
    const canvas = new OffscreenCanvas(width, height);
    this.context = canvas.getContext('2d')!;
    this.texture = new THREE.CanvasTexture(canvas);
    this.texture.minFilter = THREE.LinearFilter;
    this.texture.generateMipmaps = false;
    // Keeps soft edges from getting bright or dark fringes.
    this.texture.premultiplyAlpha = true;
  }

  /** Forces the next drawing, for example after a font or an image was loaded. */
  invalidate(): void {
    this.drawn = '?';
  }

  /** Paints something on a canvas of its own, so that it can get a shadow or an opacity as a whole. */
  protected apart(name: 'group' | 'letters', paint: Paint): OffscreenCanvas {
    const layer = this.layers.get(name) ?? new OffscreenCanvas(this.width, this.height).getContext('2d')!;
    this.layers.set(name, layer);
    layer.clearRect(0, 0, this.width, this.height);
    layer.save();
    paint(layer);
    layer.restore();
    return layer.canvas;
  }

  /** Paints only if `state` differs from the last time. */
  protected redraw(state: unknown, paint: (context: Context, width: number, height: number) => void): void {
    const key = JSON.stringify(state);
    if (key === this.drawn) return;
    this.drawn = key;
    this.context.clearRect(0, 0, this.width, this.height);
    this.context.save();
    paint(this.context, this.width, this.height);
    this.context.restore();
    this.texture.needsUpdate = true;
  }
}

/** Everything drawn from now on casts a shadow; its sizes are percent of `size`. */
export function castShadow(context: Context, shadow: Shadow, size: number): void {
  context.shadowColor = withAlpha(shadow.shadow_color, shadow.shadow_opacity);
  context.shadowBlur = (shadow.shadow_blur / 100) * size;
  context.shadowOffsetX = (shadow.shadow_x / 100) * size;
  context.shadowOffsetY = (shadow.shadow_y / 100) * size;
}

export function withAlpha(hex: string, alpha: number): string {
  return hex + Math.round(alpha * 255).toString(16).padStart(2, '0');
}
