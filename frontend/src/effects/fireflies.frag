uniform float p_glow;
uniform float p_size;
uniform float p_wander;

const float TAU = 6.2831853;

// With integers, because rounding errors would show as thin lines in the noise.
float hash(vec2 p) {
  uvec2 q = floatBitsToUint(p);
  uint n = q.x * 1597334673u ^ q.y * 3812015801u ^ floatBitsToUint(u_seed);
  n = (n ^ n >> 15) * 2246822519u;
  n = (n ^ n >> 13) * 3266489917u;
  return float(n >> 8) / 16777216.0;
}


vec3 tint(float pick) {
  return pick < 0.45 ? u_palette[1] : pick < 0.8 ? u_palette[2] : u_palette[3];
}

vec4 effect(vec2 uv) {
  float aspect = u_resolution.x / u_resolution.y;
  vec2 p = vec2(uv.x * aspect, uv.y);
  vec3 light = vec3(0.0);
  for (int i = 0; i < 46; i++) {
    float k = float(i);
    float a = hash(vec2(k, 1.0));
    float b = hash(vec2(k, 4.0));
    float c = hash(vec2(k, 7.0));
    float t = u_time * (0.1 + 0.16 * c);
    vec2 center = vec2(a, fract(b + u_time * 0.012 * (0.4 + c)) * 1.2 - 0.1);
    center += p_wander * 0.09 * vec2(sin(t * 2.1 + a * TAU) + 0.5 * sin(t * 4.7 + b * TAU), cos(t * 1.7 + c * TAU));
    float dist = length(p - vec2(center.x * aspect, center.y));

    // Every light listens to its own part of the spectrum.
    float loud = texture(u_spectrum, vec2(0.02 + 0.8 * a, 0.5)).r;
    float pulse = 0.35 + 0.35 * sin(u_time * (0.6 + b) + c * TAU) + 1.1 * loud;
    bool blurred = i < 14;
    float radius = (blurred ? 0.05 + 0.06 * c : 0.006 + 0.006 * c) * (0.6 + p_size);
    float disc = blurred
      ? smoothstep(radius, radius * 0.9, dist) * (0.13 + 0.12 * smoothstep(radius * 0.6, radius, dist))
      : smoothstep(radius, 0.0, dist) * 1.6 + 0.32 * exp(-dist / (radius * 5.0));
    vec3 color = tint(c);
    if (!blurred) color = mix(color, u_palette[4], smoothstep(radius, 0.0, dist) * 0.7);
    light += color * disc * max(pulse, 0.0) * (0.4 + p_glow);
  }
  return vec4(light, 1.0);
}
