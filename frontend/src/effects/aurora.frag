uniform float p_height;
uniform float p_glow;
uniform float p_speed;

// With integers, because rounding errors would show as thin lines in the noise.
float hash(vec2 p) {
  uvec2 q = floatBitsToUint(p);
  uint n = q.x * 1597334673u ^ q.y * 3812015801u ^ floatBitsToUint(u_seed);
  n = (n ^ n >> 15) * 2246822519u;
  n = (n ^ n >> 13) * 3266489917u;
  return float(n >> 8) / 16777216.0;
}

float noise(vec2 p) {
  vec2 i = floor(p);
  vec2 f = p - i;
  f = f * f * (3.0 - 2.0 * f);
  return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x),
             mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}

vec4 effect(vec2 uv) {
  float x = uv.x * u_resolution.x / u_resolution.y;
  float t = u_time * p_speed;
  vec3 light = vec3(0.0);
  for (int i = 0; i < 3; i++) {
    float k = float(i);
    float at = x * (1.1 + 0.4 * k) + k * 7.3;
    float base = 0.34 + 0.11 * k + 0.22 * (noise(vec2(at * 0.9 + t * 0.12, t * 0.1 + k * 3.0)) - 0.5);
    float rays = noise(vec2(at * 11.0 + 5.0 * noise(vec2(at * 2.0, t * 0.3)), t * 0.5 + k * 5.0));
    float y = uv.y - base;
    float reach = p_height * (0.25 + 0.75 * rays);
    float curtain = smoothstep(-0.015, 0.025, y) * exp(-max(y, 0.0) / reach);
    vec3 color = mix(u_palette[1], u_palette[2], smoothstep(0.0, 0.25, y));
    color = mix(color, u_palette[3], smoothstep(0.2, 0.55, y));
    light += color * curtain * (0.35 + 0.65 * rays) * (0.75 - 0.15 * k);
  }

  vec2 cell = vec2(x, uv.y) * 42.0;
  float star = hash(floor(cell));
  float twinkle = 0.6 + 0.4 * sin(u_time * (0.5 + star) + star * 40.0);
  light += u_palette[4] * step(0.94, star) * twinkle * smoothstep(0.11, 0.0, length(fract(cell) - 0.5));
  return vec4(light * (0.55 + p_glow), 1.0);
}
