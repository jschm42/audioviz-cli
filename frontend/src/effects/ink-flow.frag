uniform float p_flow;
uniform float p_drop;
uniform float p_fade;

float hash(vec2 p) {
  p = fract(p * vec2(233.34, 851.73) + u_seed);
  p += dot(p, p + 23.45);
  return fract(p.x * p.y);
}

float noise(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  f = f * f * (3.0 - 2.0 * f);
  return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x),
             mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}

float potential(vec2 p) {
  return noise(p * 2.2 + u_time * 0.07) + 0.5 * noise(p * 5.1 - u_time * 0.11)
       + 0.25 * noise(p * 11.0 + u_time * 0.17);
}

vec4 effect(vec2 uv) {
  float aspect = u_resolution.x / u_resolution.y;
  vec2 p = vec2(uv.x * aspect, uv.y);

  // Curl of a noise field: swirls without sources, so ink is only transported.
  float e = 0.01;
  vec2 curl = vec2(potential(p + vec2(0, e)) - potential(p - vec2(0, e)),
                   potential(p - vec2(e, 0)) - potential(p + vec2(e, 0))) / (2.0 * e);
  vec2 from = uv - curl * p_flow * 0.0012 / vec2(aspect, 1.0) + vec2(0.0, 0.0006);
  vec4 ink = texture(u_prev, from);
  ink *= 1.0 - (0.002 + 0.02 * p_fade);

  for (int i = 0; i < 3; i++) {
    float k = float(i);
    float slot = floor(u_time * 0.5 + k / 3.0);
    vec2 center = vec2(hash(vec2(slot, k)), 0.25 + 0.5 * hash(vec2(k, slot + 9.0)));
    vec2 d = (uv - center) * vec2(aspect, 1.0);
    float ragged = 0.035 + 0.05 * noise(p * 9.0 + slot);
    float amount = smoothstep(ragged, 0.0, length(d)) * p_drop * 0.5;
    vec3 color = i == 0 ? u_palette[1] : i == 1 ? u_palette[2] : u_palette[3];
    ink = mix(ink, vec4(color, 1.0), amount);
  }
  return clamp(ink, 0.0, 1.0);
}
