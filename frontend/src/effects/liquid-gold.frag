uniform float p_waves;
uniform float p_shine;
uniform float p_scale;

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

float layers(vec2 p) {
  return noise(p) * 0.6 + noise(p * 2.1 + 7.0) * 0.28 + noise(p * 4.3 + 3.0) * 0.12;
}

float surface(vec2 p) {
  vec2 bend = vec2(layers(p + u_time * 0.07), layers(p + vec2(5.2, 1.3) - u_time * 0.05));
  return layers(p + bend * (1.7 + 0.9 * p_waves) + vec2(0.0, u_time * 0.06));
}

vec4 effect(vec2 uv) {
  vec2 p = (uv - 0.5) * u_resolution / min(u_resolution.x, u_resolution.y) * p_scale;
  float e = 0.02;
  float height = surface(p);
  vec2 slope = vec2(surface(p + vec2(e, 0.0)) - height, surface(p + vec2(0.0, e)) - height) / e;
  vec3 normal = normalize(vec3(-slope * (0.7 + 0.7 * p_waves), 1.0));

  vec3 lamp = normalize(vec3(0.45 * sin(u_time * 0.2), 0.55, 0.75));
  float diffuse = max(dot(normal, lamp), 0.0);
  float glint = pow(max(reflect(-lamp, normal).z, 0.0), 26.0);
  float rim = pow(1.0 - normal.z, 1.4);

  vec3 color = mix(u_palette[0], u_palette[1], smoothstep(0.1, 0.85, diffuse));
  color = mix(color, u_palette[2], smoothstep(0.4, 0.75, height) * diffuse);
  color += u_palette[3] * rim * 0.45;
  color += u_palette[4] * glint * (0.35 + p_shine);
  return vec4(clamp(color, 0.0, 1.0), 1.0);
}
