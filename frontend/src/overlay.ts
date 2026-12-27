import * as THREE from 'three';

/** A transparent texture of the size of the picture that is drawn with the 2D canvas. */
export class Overlay {
  readonly texture: THREE.CanvasTexture<OffscreenCanvas>;
  private readonly context: OffscreenCanvasRenderingContext2D;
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

  /** Paints only if `state` differs from the last time. */
  protected redraw(state: unknown, paint: (context: OffscreenCanvasRenderingContext2D, width: number, height: number) => void): void {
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
