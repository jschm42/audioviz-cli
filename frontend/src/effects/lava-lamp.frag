uniform float p_size;
uniform float p_speed;
uniform float p_softness;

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
  float aspect = u_resolution.x / u_resolution.y;
  vec2 p = vec2((uv.x - 0.5) * aspect, uv.y);
  float field = 0.0;
  vec2 lean = vec2(0.0);
  for (int i = 0; i < 14; i++) {
    float k = float(i);
    float a = hash(vec2(k, 1.0));
    float b = hash(vec2(k, 5.0));
    float phase = u_time * p_speed * (0.1 + 0.12 * a) + b * TAU;
    vec2 center = vec2((hash(vec2(k, 9.0)) - 0.5) * aspect * 0.95 + 0.06 * sin(phase * 1.7 + k),
                       0.5 + 0.56 * sin(phase));
    float loud = texture(u_spectrum, vec2(0.02 + 0.7 * k / 14.0, 0.5)).r;
    float radius = (0.06 + 0.07 * a) * (0.6 + p_size) * (1.0 + 0.15 * loud);
    vec2 away = p - center;
    float part = radius * radius / (dot(away, away) + 0.0004);
    part *= part; // keeps blobs apart until they nearly touch
    field += part;
    lean += away * part;
  }
  // Pools at the top and bottom, from which the blobs rise and into which they sink.
  float rim = min(uv.y, 1.0 - uv.y) + 0.015 * sin(p.x * 5.0 + u_time * 0.3);
  field += exp(-(rim - 0.055) * 28.0);

  float edge = 0.02 + 0.35 * p_softness;
  float body = smoothstep(1.0 - edge, 1.0 + edge, field);
  vec3 liquid = mix(u_palette[0], u_palette[3], 0.25 + 0.35 * (1.0 - uv.y));
  liquid += u_palette[1] * smoothstep(0.25, 1.0, field) * 0.3;
  vec3 wax = mix(u_palette[1], u_palette[2], smoothstep(0.1, 0.9, uv.y + 0.15 * sin(p.x * 3.0 + u_time * 0.2)));
  float light = smoothstep(-0.09, 0.11, dot(lean / max(field, 0.001), normalize(vec2(-0.4, 1.0))));
  wax = mix(wax * 0.7, mix(wax, u_palette[4], 0.45), light);
  return vec4(clamp(mix(liquid, wax, body), 0.0, 1.0), 1.0);
}
