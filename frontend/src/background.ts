import { ALL_FORMATS, CanvasSink, Input, UrlSource, type InputVideoTrack, type WrappedCanvas } from 'mediabunny';
import * as THREE from 'three';
import { api } from './api';
import { momentAt, type Visible } from './loop';
import { isVideo, type Clip } from './project';
import type { Layer, StudioRenderer } from './renderer';

/** For pictures without a duration of their own. */
export const PICTURE_SECONDS = 8;
/** Going further ahead than this is faster with a jump than by decoding everything in between. */
const JUMP_SECONDS = 1.5;
/** The next clip is opened this long before it shows. */
const PRELOAD_SECONDS = 2;
/** File formats round the time of a frame, some to whole milliseconds. */
const ROUNDING = 0.001;

interface Source {
  layer: Layer;
  /** Brings the layer to a time of the clip. */
  seek: (time: number) => Promise<void>;
  close: () => void;
}

interface Video {
  input: Input;
  track: InputVideoTrack;
  first: number;
  duration: number;
  width: number;
  height: number;
}

/** Loads the pictures and videos behind the effect and hands the right ones to the renderer. */
export class Background {
  private clips: Clip[] = [];
  private lengths: number[] = [];
  private transition = 0;
  private readonly videos = new Map<string, Promise<Video>>();
  private readonly sources = new Map<string, Source>();
  private shown = '';

  constructor(
    private readonly renderer: StudioRenderer,
    private readonly size: { width: number; height: number },
    private readonly urlOf: (path: string) => string,
  ) {}

  /** Returns what is wrong with clips that cannot be shown; the loop goes on without them. */
  async setClips(clips: Clip[], transition: number): Promise<string[]> {
    const problems: string[] = [];
    const lengths = await Promise.all(clips.map(async (clip) => {
      if (!isVideo(clip.src)) return clip.duration ?? PICTURE_SECONDS;
      try {
        return clip.duration ?? (await this.video(clip.src)).duration;
      } catch (error) {
        problems.push(error instanceof Error ? error.message : String(error));
        return 0;
      }
    }));
    this.shown = '';
    this.clips = clips.filter((_, i) => lengths[i] > 0);
    this.lengths = lengths.filter((length) => length > 0);
    this.transition = transition;
    for (const [src, video] of this.videos) {
      if (clips.some((clip) => clip.src === src)) continue;
      this.videos.delete(src);
      this.keepSources(new Set([...this.sources.keys()].filter((key) => !key.endsWith(` ${src}`))));
      video.then(({ input }) => input.dispose(), () => undefined);
    }
    return problems;
  }

  /** Throws if a file cannot be read, after handing over what can be shown. */
  async show(seconds: number): Promise<void> {
    if (!this.clips.length) {
      this.keepSources(new Set());
      this.hand([], 1, '');
      return;
    }
    const still = this.clips.length === 1 && !isVideo(this.clips[0].src);
    const moment = momentAt(this.lengths, this.transition, still ? 0 : seconds);
    const visible = moment.from ? [moment.from, moment.to] : [moment.to];
    const preload = !still && moment.nextIn < PRELOAD_SECONDS;
    this.keepSources(new Set([...visible, ...(preload ? [moment.next] : [])].map((entry) => this.key(entry))));
    const results = await Promise.allSettled(visible.map(async (entry) => {
      const source = this.source(entry);
      await source.seek(entry.time);
      return source.layer;
    }));
    // Problems with the next clip are reported once it is its turn.
    if (preload) this.source(moment.next).seek(0).catch(() => undefined);
    const layers = results.map((result) => (result.status === 'fulfilled' ? result.value : null));
    const state = layers.map((layer, i) => `${this.key(visible[i])} ${layer?.texture?.version}`).join();
    this.hand(layers, moment.mix, `${state} ${moment.mix}`);
    const failed = results.find((result) => result.status === 'rejected');
    if (failed) throw failed.reason;
  }

  private hand(layers: (Layer | null)[], mix: number, state: string): void {
    if (state === this.shown) return;
    this.shown = state;
    this.renderer.setBackground(layers, mix);
  }

  private key({ showing, clip }: Visible): string {
    return `${showing} ${this.clips[clip].src}`;
  }

  private keepSources(keys: Set<string>): void {
    for (const [key, source] of this.sources) {
      if (keys.has(key)) continue;
      this.sources.delete(key);
      source.close();
    }
  }

  private source(entry: Visible): Source {
    const key = this.key(entry);
    let source = this.sources.get(key);
    if (!source) {
      const { src } = this.clips[entry.clip];
      source = isVideo(src) ? videoSource(() => this.video(src), this.size) : pictureSource(this.urlOf(src), src);
      this.sources.set(key, source);
    }
    return source;
  }

  private video(src: string): Promise<Video> {
    let video = this.videos.get(src);
    if (!video) this.videos.set(src, video = openVideo(this.urlOf(src), src));
    return video;
  }
}

async function openVideo(url: string, path: string): Promise<Video> {
  const name = path.replace('assets/', '');
  const input = new Input({ source: new UrlSource(new URL(url, location.origin)), formats: ALL_FORMATS });
  try {
    const track = await input.getPrimaryVideoTrack().catch(() => null);
    if (!track) throw new Error(`„${name}“ enthält kein lesbares Video.`);
    if (!(await track.canDecode())) {
      throw new Error(`Dieser Browser kann „${name}“ nicht abspielen (${await track.getCodec() ?? 'unbekannter Codec'}). MP4 mit H.264 geht immer.`);
    }
    const first = await track.getFirstTimestamp();
    const duration = (await track.computeDuration()) - first;
    if (!(duration > 0)) throw new Error(`„${name}“ enthält kein lesbares Video.`);
    return { input, track, first, duration, width: await track.getDisplayWidth(), height: await track.getDisplayHeight() };
  } catch (error) {
    input.dispose();
    throw error;
  }
}

function pictureSource(url: string, path: string): Source {
  const layer: Layer = { texture: null, width: 1, height: 1 };
  let bitmap: ImageBitmap | null = null;
  let closed = false;
  const loading = api.picture(url).then((loaded) => {
    if (closed) return loaded.close();
    bitmap = loaded;
    Object.assign(layer, { texture: pictureTexture(loaded), width: loaded.width, height: loaded.height });
  }, () => {
    throw new Error(`Das Bild „${path.replace('assets/', '')}“ ist nicht lesbar.`);
  });
  return {
    layer,
    seek: () => loading,
    close: () => {
      closed = true;
      layer.texture?.dispose();
      bitmap?.close();
    },
  };
}

function videoSource(open: () => Promise<Video>, size: { width: number; height: number }): Source {
  const layer: Layer = { texture: null, width: 1, height: 1 };
  let sink: CanvasSink | null = null;
  let frames: AsyncGenerator<WrappedCanvas, void, unknown> | null = null;
  let current: WrappedCanvas | null = null;
  let next: WrappedCanvas | null = null;
  let closed = false;
  const pull = async () => (await frames!.next()).value ?? null;
  const seek = async (time: number) => {
    const video = await open();
    if (closed) return;
    if (!sink) {
      const { width, height } = video;
      // Larger than the output would only cost memory.
      const scale = Math.min(1, Math.max(size.width / width, size.height / height));
      Object.assign(layer, { width, height });
      // Two canvases: the visible frame and the one after it.
      sink = new CanvasSink(video.track, {
        width: Math.max(1, Math.round(width * scale)), height: Math.max(1, Math.round(height * scale)), fit: 'fill', poolSize: 2,
      });
    }
    const wanted = video.first + (time % video.duration) + ROUNDING;
    if (!current || wanted < current.timestamp || wanted > current.timestamp + JUMP_SECONDS) {
      await frames?.return();
      frames = sink.canvases(wanted);
      current = await pull();
      next = current && await pull();
    }
    while (next && next.timestamp <= wanted) {
      current = next;
      next = await pull();
    }
    if (closed || !current) return;
    layer.texture ??= smooth(new THREE.CanvasTexture(current.canvas));
    if (layer.texture.image !== current.canvas || layer.texture.userData.timestamp !== current.timestamp) {
      layer.texture.image = current.canvas;
      layer.texture.userData.timestamp = current.timestamp;
      layer.texture.needsUpdate = true;
    }
  };
  // Preloading and showing may ask at the same time.
  let work: Promise<void> = Promise.resolve();
  return {
    layer,
    seek: (time) => (work = work.catch(() => undefined).then(() => seek(time))),
    close: () => {
      closed = true;
      work.catch(() => undefined).then(() => frames?.return()).catch(() => undefined);
      layer.texture?.dispose();
    },
  };
}

/** The bitmap must have been decoded upside down for WebGL. */
export function pictureTexture(bitmap: ImageBitmap): THREE.Texture {
  const texture = smooth(new THREE.Texture(bitmap));
  texture.needsUpdate = true;
  return texture;
}

function smooth<T extends THREE.Texture>(texture: T): T {
  texture.minFilter = texture.magFilter = THREE.LinearFilter;
  texture.generateMipmaps = false;
  return texture;
}

/** The picture itself or the first frame of a video, upside down for WebGL. */
export async function stillOf(url: string, path: string): Promise<ImageBitmap> {
  if (!isVideo(path)) return api.picture(url);
  const { input, track, first } = await openVideo(url, path);
  try {
    const frame = await new CanvasSink(track).getCanvas(first);
    return await createImageBitmap(frame!.canvas, { imageOrientation: 'flipY' });
  } finally {
    input.dispose();
  }
}
