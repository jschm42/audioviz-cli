uniform float p_speed;
uniform float p_streak;
uniform float p_nebula;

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

const float LAYERS = 7.0;

vec4 effect(vec2 uv) {
  vec2 p = (uv - 0.5) * u_resolution / min(u_resolution.x, u_resolution.y);
  vec2 outward = normalize(p + 1e-4);
  vec3 light = vec3(0.0);
  for (float k = 0.0; k < LAYERS; k++) {
    float travel = k / LAYERS + u_time * p_speed * 0.12;
    float near = fract(travel);
    float round_trip = floor(travel);
    vec2 cell = p * mix(16.0, 0.9, near) + k * 31.7 + round_trip * 5.3;
    vec2 id = floor(cell);
    float pick = hash(id);
    vec2 away = fract(cell) - 0.5 - 0.5 * (vec2(hash(id + 3.1), hash(id + 8.7)) - 0.5);
    // Longer towards the edge of the picture, like stars that rush past.
    float along = dot(away, outward) / (1.0 + p_streak * 7.0 * length(p));
    float across = dot(away, vec2(-outward.y, outward.x));
    float dist = length(vec2(along, across));
    float size = 0.018 + 0.035 * near;
    float shine = smoothstep(size, 0.0, dist) + 0.18 * smoothstep(size * 4.0, 0.0, dist);
    // Nothing may reach the border of its cell, or it would be cut off.
    shine *= smoothstep(0.5, 0.4, max(abs(fract(cell.x) - 0.5), abs(fract(cell.y) - 0.5)));
    vec3 color = mix(u_palette[4], pick > 0.8 ? u_palette[1] : u_palette[2], 0.55);
    light += color * shine * step(0.45, pick) * smoothstep(0.0, 0.3, near) * smoothstep(1.0, 0.85, near) * 1.3;
  }
  float cloud = noise(p * 2.2 + u_time * 0.03) * noise(p * 4.7 - u_time * 0.04 + 9.0);
  light += mix(u_palette[1], u_palette[3], noise(p * 1.4 + 4.0)) * cloud * p_nebula;
  return vec4(light, 1.0);
}
