import * as THREE from 'three';
import { AUDIO_SOURCES, type AnalysisTrack, type AudioFrame } from './analysis';
import type { Effect } from './effects';
import { ImageOverlay } from './images';
import { fadeAt, NOTHING, visibleAt } from './layers';
import type { LyricLine, Scene } from './project';
import { TextOverlay } from './text';
import { appearedAt } from './text-animation';

const VERTEX = `
in vec3 position;
out vec2 v_uv;
void main() {
  v_uv = position.xy * 0.5 + 0.5;
  gl_Position = vec4(position.xy, 0.0, 1.0);
}`;

const EFFECT_HEAD = `
precision highp float;
precision highp sampler2D;
in vec2 v_uv;
out vec4 out_color;
uniform vec2 u_resolution;
uniform float u_time, u_progress, u_seed;
uniform float u_level, u_bass, u_mid, u_treble, u_onset, u_beat;
uniform sampler2D u_spectrum, u_waveform, u_image, u_prev;
uniform vec3 u_palette[5];
#line 1
`;

const EFFECT_MAIN = `
void main() { out_color = effect(v_uv); }`;

const BACKGROUND = `
precision highp float;
precision highp sampler2D;
in vec2 v_uv;
out vec4 out_color;
uniform sampler2D u_from, u_to;
uniform vec3 u_from_scale, u_to_scale; // z: whether there is a picture
uniform float u_mix;
vec4 layer(sampler2D picture, vec3 scale) {
  vec2 at = (v_uv - 0.5) * scale.xy + 0.5;
  vec4 color = vec4(textureLod(picture, at, 0.0).rgb, 1.0);
  return scale.z > 0.5 && all(greaterThanEqual(at, vec2(0.0))) && all(lessThanEqual(at, vec2(1.0))) ? color : vec4(0.0);
}
void main() { out_color = mix(layer(u_from, u_from_scale), layer(u_to, u_to_scale), u_mix); }`;

const COMPOSITE = `
precision highp float;
precision highp sampler2D;
in vec2 v_uv;
out vec4 out_color;
uniform sampler2D u_image, u_effect, u_images, u_text, u_lyrics, u_spectrum, u_waveform;
uniform vec2 u_resolution;
uniform vec3 u_background, u_look_color, u_look_color_end;
uniform vec4 u_look_area; // centre and size, 0..1, origin at the bottom left
uniform float u_brightness, u_screen, u_effect_opacity, u_lyrics_opacity, u_images_opacity, u_text_opacity;
uniform float u_look_opacity, u_look_thickness, u_look_gain;
uniform int u_look_style; // -1 off, 0 bars, 1 mirrored bars, 2 line, 3 area

float wave(float x) {
  float at = clamp(x, 0.0, 1.0) * float(textureSize(u_waveform, 0).x - 1);
  int i = int(at);
  float a = texelFetch(u_waveform, ivec2(i, 0), 0).r;
  float b = texelFetch(u_waveform, ivec2(min(i + 1, textureSize(u_waveform, 0).x - 1), 0), 0).r;
  return clamp(mix(a, b, fract(at)) * u_look_gain, -1.0, 1.0);
}

float visualizer(vec2 p) {
  vec2 pixel = 1.0 / (u_look_area.zw * u_resolution);
  if (u_look_style <= 1) {
    if (p.x < 0.0 || p.x >= 1.0 || p.y < 0.0 || p.y > 1.0) return 0.0;
    float bars = float(textureSize(u_spectrum, 0).x);
    float at = p.x * bars;
    float loud = min(texelFetch(u_spectrum, ivec2(int(at), 0), 0).r * u_look_gain, 1.0);
    float edge = pixel.x * bars;
    float side = 1.0 - smoothstep(0.5 * u_look_thickness, 0.5 * u_look_thickness + edge, abs(fract(at) - 0.5) + edge * 0.5);
    float level = u_look_style == 0 ? p.y : abs(p.y - 0.5) * 2.0;
    return side * (1.0 - smoothstep(loud, loud + pixel.y, level));
  }
  if (p.x < 0.0 || p.x > 1.0) return 0.0;
  float y = wave(p.x) * 0.5;
  if (u_look_style == 3) return 1.0 - smoothstep(abs(y), abs(y) + pixel.y * 1.5, abs(p.y - 0.5));
  // Distance to the line itself, so that steep parts do not get thinner.
  float slope = (wave(p.x + pixel.x) * 0.5 - y) / pixel.y;
  float away = abs(p.y - 0.5 - y) / pixel.y / sqrt(1.0 + slope * slope);
  float radius = max(0.7, u_look_thickness * 0.008 * min(u_resolution.x, u_resolution.y));
  return 1.0 - smoothstep(radius - 0.8, radius + 0.8, away);
}

vec3 over(vec3 color, vec4 premultiplied) { return color * (1.0 - premultiplied.a) + premultiplied.rgb; }

void main() {
  vec4 image = texture(u_image, v_uv);
  vec3 color = u_background * (1.0 - image.a) + image.rgb * u_brightness;
  // Effects return premultiplied alpha, so trails can fade without dark edges.
  vec4 fx = clamp(texture(u_effect, v_uv), 0.0, 1.0) * u_effect_opacity;
  color = u_screen > 0.5 ? 1.0 - (1.0 - color) * (1.0 - fx.rgb) : over(color, fx);
  if (u_look_style >= 0) {
    vec2 p = (v_uv - u_look_area.xy) / u_look_area.zw + 0.5;
    color = mix(color, mix(u_look_color, u_look_color_end, clamp(p.x, 0.0, 1.0)), visualizer(p) * u_look_opacity);
  }
  color = over(color, texture(u_images, v_uv) * u_images_opacity);
  color = over(color, texture(u_lyrics, v_uv) * u_lyrics_opacity);
  out_color = vec4(over(color, texture(u_text, v_uv) * u_text_opacity), 1.0);
}`;

const LOOKS = ['bars', 'mirror', 'line', 'area'];

/** A picture or video frame of the background; without a texture nothing is drawn. */
export interface Layer {
  texture: THREE.Texture | null;
  width: number;
  height: number;
}

/** Longest run of missed frames that is simulated instead of starting over. */
const MAX_CATCH_UP = 6;

export interface RendererOptions {
  canvas: OffscreenCanvas;
  width: number;
  height: number;
  track: AnalysisTrack;
}

/** Draws frame N of a song. The picture depends on N only, never on a clock. */
export class StudioRenderer {
  private readonly gl: THREE.WebGLRenderer;
  private readonly camera = new THREE.Camera();
  private readonly stage = new THREE.Scene();
  private readonly quad: THREE.Mesh<THREE.PlaneGeometry, THREE.Material>;
  private readonly composite: THREE.RawShaderMaterial;
  private readonly spectrum: THREE.DataTexture;
  private readonly waveform: THREE.DataTexture;
  private readonly noEffect = emptyTexture();
  private readonly image: THREE.WebGLRenderTarget;
  private readonly mixer: THREE.RawShaderMaterial;
  private layers: (Layer | null)[] = [];
  private imageChanged = true;
  readonly images: ImageOverlay;
  private readonly text: TextOverlay;
  private readonly lyrics: TextOverlay;
  private scene: Scene | null = null;
  private targets: [THREE.WebGLRenderTarget, THREE.WebGLRenderTarget];
  private effect: Effect | null = null;
  private material: THREE.RawShaderMaterial | null = null;
  private lastFrame = -1;
  private shaderError: string | null = null;

  constructor(private readonly options: RendererOptions) {
    const { canvas, width, height, track } = options;
    this.gl = new THREE.WebGLRenderer({ canvas, antialias: false, alpha: false, powerPreference: 'high-performance' });
    this.gl.setPixelRatio(1);
    this.gl.setSize(width, height, false);
    this.gl.autoClear = false;
    this.gl.debug.onShaderError = (gl, _program, _vertex, fragment) => {
      this.shaderError = gl.getShaderInfoLog(fragment)?.replace(/\0/g, '').trim() || 'Shader could not be linked';
    };

    const target = () =>
      new THREE.WebGLRenderTarget(width, height, { type: THREE.HalfFloatType, depthBuffer: false });
    this.targets = [target(), target()];
    this.image = new THREE.WebGLRenderTarget(width, height, { depthBuffer: false });
    this.spectrum = dataRow(track.info.layout.spectrum);
    this.waveform = dataRow(track.info.layout.waveform);
    this.images = new ImageOverlay(width, height);
    this.text = new TextOverlay(width, height);
    this.lyrics = new TextOverlay(width, height);

    this.mixer = fullscreenMaterial(BACKGROUND, {
      u_from: { value: this.noEffect },
      u_to: { value: this.noEffect },
      u_from_scale: { value: new THREE.Vector3() },
      u_to_scale: { value: new THREE.Vector3() },
      u_mix: { value: 1 },
    });
    this.composite = fullscreenMaterial(COMPOSITE, {
      u_image: { value: this.image.texture },
      u_effect: { value: this.noEffect },
      u_images: { value: this.images.texture },
      u_text: { value: this.text.texture },
      u_lyrics: { value: this.lyrics.texture },
      u_spectrum: { value: this.spectrum },
      u_waveform: { value: this.waveform },
      u_resolution: { value: new THREE.Vector2(width, height) },
      u_background: { value: new THREE.Vector3() },
      u_look_color: { value: new THREE.Vector3() },
      u_look_color_end: { value: new THREE.Vector3() },
      u_look_area: { value: new THREE.Vector4() },
      u_brightness: { value: 1 },
      u_screen: { value: 0 },
      u_effect_opacity: { value: 1 },
      u_lyrics_opacity: { value: 0 },
      u_images_opacity: { value: 0 },
      u_text_opacity: { value: 0 },
      u_look_opacity: { value: 1 },
      u_look_thickness: { value: 1 },
      u_look_gain: { value: 1 },
      u_look_style: { value: -1 },
    });
    this.quad = new THREE.Mesh<THREE.PlaneGeometry, THREE.Material>(new THREE.PlaneGeometry(2, 2), this.composite);
    this.quad.frustumCulled = false;
    this.stage.add(this.quad);
  }

  /** One picture, or two of which the second has faded in by `mix`. */
  setBackground(layers: (Layer | null)[], mix: number): void {
    this.layers = layers;
    this.mixer.uniforms.u_mix.value = mix;
    this.imageChanged = true;
  }

  fontsChanged(): void {
    this.text.invalidate();
    this.lyrics.invalidate();
    if (this.scene) this.setScene(this.scene);
  }

  /** Throws if the shader of a new effect is broken; everything else is applied before. */
  setScene(scene: Scene): void {
    this.scene = scene;
    const { background, visualizer: look } = scene;
    const uniforms = this.composite.uniforms;
    uniforms.u_background.value = hexToVector(background.color);
    uniforms.u_brightness.value = background.brightness;
    this.imageChanged = true;
    uniforms.u_effect_opacity.value = scene.effectOpacity;
    uniforms.u_look_style.value = look.enabled ? LOOKS.indexOf(look.style) : -1;
    uniforms.u_look_color.value = hexToVector(look.color);
    uniforms.u_look_color_end.value = hexToVector(look.color_end);
    uniforms.u_look_area.value = new THREE.Vector4(look.x, 1 - look.y, look.width, look.height);
    uniforms.u_look_opacity.value = look.opacity;
    uniforms.u_look_thickness.value = look.thickness;
    uniforms.u_look_gain.value = look.gain;
    this.setEffect(scene.effect);
  }

  /** Throws with the compiler log and keeps the current effect if the shader is broken. */
  private setEffect(effect: Effect | null): void {
    if (!effect) {
      this.material?.dispose();
      this.material = this.effect = null;
      this.composite.uniforms.u_effect.value = this.noEffect;
      return;
    }
    const same = this.effect && this.material && this.effect.shader === effect.shader
      && Object.keys(this.effect.params).join() === Object.keys(effect.params).join();
    if (!same) this.compile(effect);
    this.material!.uniforms.u_palette.value = effect.palette.map(hexToVector);
    this.composite.uniforms.u_screen.value = effect.blend === 'screen' ? 1 : 0;
    if (same && JSON.stringify(this.effect) !== JSON.stringify(effect) && effect.historySeconds === 0) {
      this.lastFrame = -1; // otherwise a paused preview would keep showing the old values
    }
    this.effect = effect;
  }

  private compile(effect: Effect): void {
    const { width, height } = this.options;
    const material = fullscreenMaterial(EFFECT_HEAD + effect.shader + EFFECT_MAIN, {
      u_resolution: { value: new THREE.Vector2(width, height) },
      u_time: { value: 0 },
      u_progress: { value: 0 },
      u_seed: { value: 0.37 },
      ...Object.fromEntries(AUDIO_SOURCES.map((name) => [`u_${name}`, { value: 0 }])),
      u_spectrum: { value: this.spectrum },
      u_waveform: { value: this.waveform },
      u_image: { value: this.image.texture },
      u_prev: { value: null },
      u_palette: { value: effect.palette.map(hexToVector) },
      ...Object.fromEntries(Object.keys(effect.params).map((name) => [`p_${name}`, { value: 0 }])),
    });
    this.shaderError = null;
    this.draw(material, this.targets[0]);
    if (this.shaderError) {
      material.dispose();
      throw new Error(this.shaderError);
    }
    this.material?.dispose();
    this.material = material;
    this.lastFrame = -1;
  }

  renderFrame(frame: number): void {
    if (this.imageChanged) {
      this.drawBackground();
      this.imageChanged = false;
      // Otherwise a paused preview would keep the effect of the old picture.
      if (frame === this.lastFrame) this.lastFrame = -1;
    }
    if (this.effect) this.renderEffect(this.effect, frame);
    this.setAudio(frame);
    const seconds = frame / this.options.track.info.fps;
    this.drawLyrics(seconds);
    this.drawTexts(seconds);
    this.drawImages(seconds);
    this.draw(this.composite, null);
  }

  /** Fits and blends the pictures once, so that effects see what will be behind them. */
  private drawBackground(): void {
    const canvas = this.options.width / this.options.height;
    const cover = this.scene?.background.fit !== 'contain';
    const scale = (layer: Layer | null) => {
      if (!layer?.texture) return new THREE.Vector3(1, 1, 0);
      const ratio = layer.width / layer.height / canvas;
      return cover === ratio > 1 ? new THREE.Vector3(1 / ratio, 1, 1) : new THREE.Vector3(1, ratio, 1);
    };
    const to = this.layers.at(-1) ?? null;
    const from = this.layers.length > 1 ? this.layers[0] : null;
    const uniforms = this.mixer.uniforms;
    uniforms.u_from.value = from?.texture ?? this.noEffect;
    uniforms.u_to.value = to?.texture ?? this.noEffect;
    uniforms.u_from_scale.value = scale(from);
    uniforms.u_to_scale.value = scale(to);
    this.draw(this.mixer, this.image);
  }

  private renderEffect(effect: Effect, frame: number): void {
    if (effect.historySeconds > 0) {
      const missed = frame - this.lastFrame;
      if (this.lastFrame < 0 || missed < 0 || missed > MAX_CATCH_UP) {
        this.clearHistory();
        this.lastFrame = Math.max(0, frame - Math.ceil(effect.historySeconds * this.options.track.info.fps)) - 1;
      }
      // shortcut: the lead-in sees the current background, which only matters for effects that keep
      // a trail of a moving picture. The export of a whole song draws every frame in order and is
      // exact, a Short has such a lead-in as well.
      while (this.lastFrame < frame) this.step(this.lastFrame + 1);
    } else if (frame !== this.lastFrame) {
      this.step(frame);
    }
    this.composite.uniforms.u_effect.value = this.targets[0].texture;
  }

  private drawImages(seconds: number): void {
    const layer = this.scene?.images;
    const { items, opacity } = layer ? visibleAt(layer, seconds, this.options.track.info.duration) : NOTHING;
    if (opacity > 0) this.images.draw(items);
    this.composite.uniforms.u_images_opacity.value = opacity;
  }

  private drawTexts(seconds: number): void {
    const layer = this.scene?.text;
    const { items, opacity, time, length } = layer ? visibleAt(layer, seconds, this.options.track.info.duration) : NOTHING;
    // Keeps the drawn texts while nothing is visible, they are often needed again.
    if (opacity > 0) {
      this.text.draw(items.map(({ content, style }) => ({ content, style, appeared: appearedAt(style, time, length) })));
    }
    this.composite.uniforms.u_text_opacity.value = opacity;
  }

  private drawLyrics(seconds: number): void {
    const lyrics = this.scene?.lyrics;
    const time = seconds - (lyrics?.offset ?? 0);
    const line = lyrics?.lines.findLast((entry: LyricLine) => entry.start <= time);
    if (!lyrics || !line || time >= line.end) {
      this.composite.uniforms.u_lyrics_opacity.value = 0;
      return;
    }
    const [shown, length] = [time - line.start, line.end - line.start];
    this.lyrics.draw([{ content: line.text, style: lyrics.style, appeared: appearedAt(lyrics.style, shown, length) }]);
    this.composite.uniforms.u_lyrics_opacity.value = fadeAt(shown, length, lyrics.fade);
  }

  private setAudio(frame: number): AudioFrame {
    const audio = this.options.track.frame(frame);
    (this.spectrum.image.data as Float32Array).set(audio.spectrum);
    (this.waveform.image.data as Float32Array).set(audio.waveform);
    this.spectrum.needsUpdate = this.waveform.needsUpdate = true;
    return audio;
  }

  /** Reads one pixel, which forces the GPU to finish. Used for timing. */
  finish(): void {
    const gl = this.gl.getContext();
    gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(4));
  }

  /** RGBA of the last frame, bottom row first. Call it right after renderFrame. */
  readPixels(): Uint8Array {
    const { width, height } = this.options;
    const pixels = new Uint8Array(width * height * 4);
    const gl = this.gl.getContext();
    gl.readPixels(0, 0, width, height, gl.RGBA, gl.UNSIGNED_BYTE, pixels);
    return pixels;
  }

  gpuName(): string {
    const gl = this.gl.getContext();
    const info = gl.getExtension('WEBGL_debug_renderer_info');
    return String(gl.getParameter(info ? info.UNMASKED_RENDERER_WEBGL : gl.RENDERER));
  }

  private step(frame: number): void {
    const { track } = this.options;
    const audio = this.setAudio(frame);
    const uniforms = this.material!.uniforms;
    uniforms.u_time.value = frame / track.info.fps;
    uniforms.u_progress.value = frame / track.frameCount;
    for (const name of AUDIO_SOURCES) uniforms[`u_${name}`].value = audio.scalars[name];
    this.applyParams(uniforms, audio);
    uniforms.u_prev.value = this.targets[0].texture;
    this.draw(this.material!, this.targets[1]);
    this.targets.reverse();
    this.lastFrame = frame;
  }

  private applyParams(uniforms: THREE.RawShaderMaterial['uniforms'], audio: AudioFrame): void {
    for (const [name, param] of Object.entries(this.effect!.params)) {
      const mod = param.mod ? param.mod.amount * audio.scalars[param.mod.source] : 0;
      uniforms[`p_${name}`].value = Math.min(param.max, Math.max(param.min, param.value + mod));
    }
  }

  private clearHistory(): void {
    this.gl.setClearColor(0x000000, 0);
    for (const target of this.targets) {
      this.gl.setRenderTarget(target);
      this.gl.clear();
    }
  }

  private draw(material: THREE.Material, target: THREE.WebGLRenderTarget | null): void {
    this.quad.material = material;
    this.gl.setRenderTarget(target);
    this.gl.render(this.stage, this.camera);
  }
}

function fullscreenMaterial(fragmentShader: string, uniforms: THREE.RawShaderMaterial['uniforms']) {
  return new THREE.RawShaderMaterial({
    glslVersion: THREE.GLSL3,
    vertexShader: VERTEX,
    fragmentShader,
    uniforms,
    depthTest: false,
    depthWrite: false,
    blending: THREE.NoBlending,
  });
}

function emptyTexture(): THREE.DataTexture {
  const texture = new THREE.DataTexture(new Uint8Array(4), 1, 1);
  texture.needsUpdate = true;
  return texture;
}

function dataRow(length: number): THREE.DataTexture {
  // Half floats would need conversion; linear filtering of 32-bit floats is an extension.
  const texture = new THREE.DataTexture(new Float32Array(length), length, 1, THREE.RedFormat, THREE.FloatType);
  texture.minFilter = texture.magFilter = THREE.NearestFilter;
  return texture;
}

function hexToVector(hex: string): THREE.Vector3 {
  const value = parseInt(hex.slice(1), 16);
  return new THREE.Vector3((value >> 16) / 255, ((value >> 8) & 255) / 255, (value & 255) / 255);
}
