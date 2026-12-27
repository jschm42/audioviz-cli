uniform float p_speed;
uniform float p_twist;
uniform float p_glow;

const float TAU = 6.2831853;

// With integers, because rounding errors would show as thin lines in the noise.
float hash(vec2 p) {
  uvec2 q = floatBitsToUint(p);
  uint n = q.x * 1597334673u ^ q.y * 3812015801u ^ floatBitsToUint(u_seed);
  n = (n ^ n >> 15) * 2246822519u;
  n = (n ^ n >> 13) * 3266489917u;
  return float(n >> 8) / 16777216.0;
}


vec4 effect(vec2 uv) {
  vec2 p = (uv - 0.5) * u_resolution / min(u_resolution.x, u_resolution.y);
  p += 0.07 * vec2(sin(u_time * 0.31), cos(u_time * 0.23));
  float angle = atan(p.y, p.x) / TAU + 0.5;

  // Between a circle and an octagon, so that the walls catch the eye.
  float corner = cos((fract(angle * 8.0) - 0.5) * TAU / 8.0);
  float dist = length(p) * mix(1.0, corner, 0.8);
  float depth = 0.42 / max(dist, 0.02);
  float z = depth + u_time * p_speed;

  float ring = floor(z);
  float inside = fract(z);
  float turned = fract(angle + p_twist * 0.05 * depth + hash(vec2(ring, 2.0)));
  float panel = floor(turned * 16.0);
  float pick = hash(vec2(ring, panel));
  float loud = texture(u_spectrum, vec2(abs(turned * 2.0 - 1.0) * 0.8 + 0.02, 0.5)).r;

  float line = exp(-abs(inside - 0.5) * 16.0);
  float halo = exp(-abs(inside - 0.5) * 4.5);
  float seams = smoothstep(0.42, 0.5, abs(fract(turned * 16.0) - 0.5));
  vec3 tint = mod(ring, 3.0) < 1.0 ? u_palette[1] : mod(ring, 3.0) < 2.0 ? u_palette[2] : u_palette[3];
  vec3 color = u_palette[0];
  color += tint * (halo * 0.35 + line * (0.6 + p_glow));
  color += tint * step(0.6, pick) * loud * 0.9 * smoothstep(0.5, 0.2, abs(inside - 0.5));
  color += tint * seams * 0.16;
  // Far away the rings are thinner than a pixel, so they fade into the light at the end.
  float far = smoothstep(0.03, 0.3, dist);
  color = mix(u_palette[4] * (0.25 + 0.5 * p_glow), color, far);
  return vec4(clamp(color, 0.0, 1.0), 1.0);
}
