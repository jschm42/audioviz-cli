uniform float p_radius;
uniform float p_height;
uniform float p_spin;

const float TAU = 6.2831853;

vec4 effect(vec2 uv) {
  float side = min(u_resolution.x, u_resolution.y);
  vec2 p = (uv - 0.5) * u_resolution / side;
  float dist = length(p);
  float angle = fract(atan(p.y, p.x) / TAU + 0.25 + u_time * p_spin * 0.1);

  // Mirror the spectrum so that the ring closes without a seam.
  float bars = 128.0;
  float bar = (floor(angle * bars) + 0.5) / bars;
  float bin = 1.0 - abs(bar * 2.0 - 1.0);
  float amount = texture(u_spectrum, vec2(bin, 0.5)).r;

  float top = p_radius + 0.006 + p_height * amount * amount;
  float edge = 1.5 / side;
  float body = smoothstep(p_radius - edge, p_radius + edge, dist)
             * (1.0 - smoothstep(top - edge, top + edge, dist));
  float gap = abs(fract(angle * bars) - 0.5) * 2.0;
  body *= 1.0 - smoothstep(0.55, 0.75, gap);

  float halo = exp(-abs(dist - p_radius) * 22.0) * (0.12 + 0.45 * u_level);
  float wave = texture(u_waveform, vec2(1.0 - abs(angle * 2.0 - 1.0), 0.5)).r;
  float line = 1.0 - smoothstep(0.0, 4.0 * edge, abs(dist - p_radius * 0.86 - wave * 0.05));

  vec3 color = mix(u_palette[1], u_palette[3], bin);
  color = mix(color, u_palette[4], smoothstep(p_radius, p_radius + p_height, dist) * 0.6);
  vec3 light = color * body + u_palette[2] * halo + u_palette[4] * line * 0.7;
  return vec4(light, 1.0);
}
