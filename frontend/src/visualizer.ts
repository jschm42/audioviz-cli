import * as THREE from 'three';
import type { AnalysisTrack } from './analysis';
import { dataRow, emptyTexture, fullscreenMaterial, hexToVector, type Draw } from './gpu';
import type { Visualizer } from './project';
import { barsAt, MAX_BARS } from './spectrum';

// The order is the number of the style in the shader.
const STYLES: Visualizer['style'][] = ['bars', 'mirror', 'dots', 'line', 'area', 'curve', 'hills'];
const GRADIENTS: Visualizer['gradient'][] = ['across', 'up', 'loudness'];
/** The glow is drawn smaller, it has no sharp edges. */
const GLOW_SCALE = 4;

const SHAPES = `
precision highp float;
precision highp sampler2D;
in vec2 v_uv;
out vec4 out_color;
uniform sampler2D u_bars, u_waveform; // u_bars: height and peak marker
uniform vec2 u_resolution, u_center, u_size; // centre 0..1 from the bottom left, size in pixels
uniform vec3 u_colors[3];
uniform float u_thickness, u_gain, u_radius, u_angle, u_scale, u_roundness;
uniform int u_style, u_count, u_segments, u_gradient;
uniform bool u_ring, u_peaks;

const float TAU = 6.28318530718;
const int MIRROR = 1, DOTS = 2, LINE = 3, AREA = 4, HILLS = 6;

float wave_point(float x) {
  float at = clamp(x, 0.0, 1.0) * float(textureSize(u_waveform, 0).x - 1);
  int i = int(at);
  float a = texelFetch(u_waveform, ivec2(i, 0), 0).r;
  float b = texelFetch(u_waveform, ivec2(min(i + 1, textureSize(u_waveform, 0).x - 1), 0), 0).r;
  return clamp(mix(a, b, fract(at)) * u_gain, -1.0, 1.0);
}

float wave(float x) {
  if (!u_ring) return wave_point(x);
  // Leads back to the first point, so that the ring closes.
  x = fract(x);
  return mix(wave_point(x), wave_point(0.0), smoothstep(0.85, 1.0, x));
}

float bar(int i) {
  i = u_ring ? (i + u_count) % u_count : clamp(i, 0, u_count - 1);
  return texelFetch(u_bars, ivec2(i, 0), 0).r;
}

// A smooth curve through the heights of all bars.
float curve(float x) {
  float at = x * float(u_count) - 0.5;
  int i = int(floor(at));
  float t = at - floor(at), a = bar(i - 1), b = bar(i), c = bar(i + 1), d = bar(i + 2);
  return clamp(b + 0.5 * t * (c - a + t * (2.0 * a - 5.0 * b + 4.0 * c - d + t * (3.0 * (b - c) + d - a))), 0.0, 1.0);
}

// How much of a pixel a box with round corners covers.
float box(float across, float y, float low, float high, float half_width) {
  vec2 size = vec2(half_width, max(0.0, high - low) * 0.5);
  float corner = u_roundness * min(size.x, size.y);
  vec2 q = abs(vec2(across, y - (low + high) * 0.5)) - size + corner;
  float away = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - corner;
  return clamp(0.5 - away, 0.0, 1.0) * min(1.0, 2.0 * min(size.x, size.y));
}

float segments(float across, float y, float span, vec2 loud, float half_width) {
  float count = float(u_segments), row = floor(y / span * count), tall = span / count;
  bool lit = row < round(loud.x * count) || (u_peaks && row == round(loud.y * count) - 1.0);
  return lit && row >= 0.0 ? box(across, y, (row + 0.12) * tall, (row + 0.88) * tall, half_width) : 0.0;
}

// across and y in pixels, y from the start of the bar.
float bars(float across, float y, float span, vec2 loud, float half_width) {
  if (u_style == DOTS) {
    float dot_at = clamp(half_width + 0.5 - length(vec2(across, y - loud.x * span)), 0.0, 1.0);
    if (!u_peaks) return dot_at;
    return max(dot_at, clamp(half_width * 0.5 + 0.5 - length(vec2(across, y - loud.y * span)), 0.0, 1.0));
  }
  if (u_segments > 0) return segments(across, y, span, loud, half_width);
  // Mirrored bars are one box around their middle.
  float covered = box(across, y, u_style == MIRROR ? -loud.x * span : 0.0, loud.x * span, half_width);
  if (!u_peaks || loud.y < 0.01) return covered;
  float marker = max(2.0, 0.004 * min(u_resolution.x, u_resolution.y));
  return max(covered, box(across, y, loud.y * span, loud.y * span + marker, half_width));
}

float line(float height, float next, float y) {
  // Distance to the line itself, so that steep parts do not get thinner.
  float slope = next - height;
  float radius = max(0.7, u_thickness * 0.008 * min(u_resolution.x, u_resolution.y));
  return 1.0 - smoothstep(radius - 0.8, radius + 0.8, abs(y - height) / sqrt(1.0 + slope * slope));
}

vec3 tint(float x, float height, float loud) {
  // A ring starts and ends at the top, so its colors go down on both sides.
  float t = u_gradient == 1 ? height : u_gradient == 2 ? loud : u_ring ? 1.0 - abs(2.0 * x - 1.0) : x;
  t = clamp(t, 0.0, 1.0) * 2.0;
  return t < 1.0 ? mix(u_colors[0], u_colors[1], t) : mix(u_colors[1], u_colors[2], t - 1.0);
}

void main() {
  vec2 d = (v_uv - u_center) * u_resolution / u_scale;
  vec2 p = vec2(cos(u_angle) * d.x - sin(u_angle) * d.y, sin(u_angle) * d.x + cos(u_angle) * d.y);
  bool centered = u_style == MIRROR || u_style == LINE || u_style == AREA;
  float span = centered ? u_size.y * 0.5 : u_size.y;
  float x = u_ring ? fract(atan(p.x, p.y) / TAU) : p.x / u_size.x + 0.5;
  float y = u_ring ? length(p) - u_radius : centered ? p.y : p.y + u_size.y * 0.5;
  float around = u_ring ? TAU * u_radius : u_size.x;
  out_color = vec4(0.0);
  if (x < 0.0 || x > 1.0) return;

  float covered, loud;
  if (u_style <= DOTS) {
    int i = min(int(x * float(u_count)), u_count - 1);
    float middle = (float(i) + 0.5) / float(u_count);
    float across = (x - middle) * around;
    if (u_ring) {
      vec2 out_ward = vec2(sin(middle * TAU), cos(middle * TAU));
      across = dot(p, vec2(out_ward.y, -out_ward.x));
      y = dot(p, out_ward) - u_radius;
    }
    vec2 heights = texelFetch(u_bars, ivec2(i, 0), 0).rg;
    loud = heights.x;
    if (u_style == MIRROR) y = abs(y);
    covered = bars(across, y, span, heights, 0.5 * u_thickness * around / float(u_count));
  } else {
    float step_x = 1.0 / max(1.0, u_ring ? TAU * length(p) : around);
    bool is_wave = u_style == LINE || u_style == AREA;
    float value = is_wave ? wave(x) : curve(x);
    loud = abs(value);
    if (u_style == AREA) covered = 1.0 - smoothstep(loud * span, loud * span + 1.5, abs(y));
    else if (u_style == HILLS) covered = (1.0 - smoothstep(loud * span, loud * span + 1.5, y)) * clamp(y + 0.5, 0.0, 1.0);
    else covered = line(value * span, (is_wave ? wave(x + step_x) : curve(x + step_x)) * span, y);
  }
  out_color = vec4(tint(x, abs(y) / span, loud), 1.0) * covered;
}`;

const BLUR = `
precision highp float;
precision highp sampler2D;
in vec2 v_uv;
out vec4 out_color;
uniform sampler2D u_from;
uniform vec2 u_step, u_side; // the distance between samples, and across to it to skip no row
void main() {
  vec4 sum = vec4(0.0);
  float total = 0.0;
  for (int i = -16; i <= 16; i++) {
    float weight = exp(-0.5 * float(i * i) / 42.0);
    vec2 at = v_uv + float(i) * u_step;
    sum += weight * 0.5 * (texture(u_from, at + u_side) + texture(u_from, at - u_side));
    total += weight;
  }
  out_color = sum / total;
}`;

/** Draws frequencies or the waveform of a frame, with premultiplied alpha. */
export class VisualizerLayer {
  private readonly nothing = emptyTexture();
  private readonly bars = dataRow(MAX_BARS, THREE.RGFormat);
  private readonly shapes: THREE.RawShaderMaterial;
  private readonly blur: THREE.RawShaderMaterial;
  private readonly target: THREE.WebGLRenderTarget;
  private readonly glows: [THREE.WebGLRenderTarget, THREE.WebGLRenderTarget];
  private look: Visualizer | null = null;
  texture: THREE.Texture = this.nothing;
  glow: THREE.Texture = this.nothing;

  constructor(private readonly width: number, private readonly height: number, waveform: THREE.DataTexture) {
    const target = (scale: number) => new THREE.WebGLRenderTarget(
      Math.ceil(width / scale), Math.ceil(height / scale), { type: THREE.HalfFloatType, depthBuffer: false });
    this.target = target(1);
    this.glows = [target(GLOW_SCALE), target(GLOW_SCALE)];
    this.shapes = fullscreenMaterial(SHAPES, {
      u_bars: { value: this.bars },
      u_waveform: { value: waveform },
      u_resolution: { value: new THREE.Vector2(width, height) },
      u_center: { value: new THREE.Vector2() },
      u_size: { value: new THREE.Vector2() },
      u_colors: { value: [] },
      ...Object.fromEntries(['thickness', 'gain', 'radius', 'angle', 'scale', 'roundness', 'style', 'count', 'segments', 'gradient']
        .map((name) => [`u_${name}`, { value: 0 }])),
      u_ring: { value: false },
      u_peaks: { value: false },
    });
    this.blur = fullscreenMaterial(BLUR, {
      u_from: { value: this.nothing },
      u_step: { value: new THREE.Vector2() },
      u_side: { value: new THREE.Vector2() },
    });
  }

  setLook(look: Visualizer): void {
    this.look = look.enabled ? look : null;
    const uniforms = this.shapes.uniforms;
    const [start, end] = [hexToVector(look.color), hexToVector(look.color_end)];
    uniforms.u_colors.value = [start, look.color_mid ? hexToVector(look.color_mid) : start.clone().lerp(end, 0.5), end];
    uniforms.u_center.value.set(look.x, 1 - look.y);
    uniforms.u_size.value.set(look.width * this.width, look.height * this.height);
    uniforms.u_radius.value = look.radius * Math.min(this.width, this.height);
    uniforms.u_thickness.value = look.thickness;
    uniforms.u_gain.value = look.gain;
    uniforms.u_roundness.value = look.roundness;
    uniforms.u_segments.value = look.segments;
    uniforms.u_count.value = look.bars;
    uniforms.u_style.value = STYLES.indexOf(look.style);
    uniforms.u_gradient.value = GRADIENTS.indexOf(look.gradient);
    uniforms.u_ring.value = look.shape === 'ring';
    uniforms.u_peaks.value = look.peak_hold > 0;
  }

  /** The waveform texture has to hold this frame already. */
  render(draw: Draw, track: AnalysisTrack, frame: number): void {
    const { look } = this;
    this.texture = this.glow = this.nothing;
    if (!look) return;
    const { fps } = track.info;
    (this.bars.image.data as Float32Array).set(barsAt(look, (at) => track.spectrum(at), frame, fps));
    this.bars.needsUpdate = true;
    const uniforms = this.shapes.uniforms;
    const spin = look.shape === 'ring' ? (look.spin * frame) / fps : 0;
    uniforms.u_angle.value = THREE.MathUtils.degToRad((look.rotation + spin) % 360);
    uniforms.u_scale.value = 1 + 0.5 * look.pulse * track.frame(frame).scalars.bass;
    draw(this.shapes, this.target);
    this.texture = this.target.texture;
    if (look.glow > 0) this.renderGlow(draw);
  }

  private renderGlow(draw: Draw): void {
    const { u_from: from, u_step: step, u_side: side } = this.blur.uniforms;
    const distance = Math.min(this.width, this.height) * 0.004;
    from.value = this.target.texture;
    step.value.set(distance / this.width, 0);
    side.value.set(0, 1 / this.height);
    draw(this.blur, this.glows[0]);
    from.value = this.glows[0].texture;
    step.value.set(0, distance / this.height);
    side.value.set(0, 0);
    draw(this.blur, this.glows[1]);
    this.glow = this.glows[1].texture;
  }
}
