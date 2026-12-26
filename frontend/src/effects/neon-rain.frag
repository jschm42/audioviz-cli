uniform float p_density;
uniform float p_glow;
uniform float p_ripple;

float hash(vec2 p) {
  p = fract(p * vec2(123.34, 456.21) + u_seed);
  p += dot(p, p + 45.32);
  return fract(p.x * p.y);
}

vec3 neon(float pick) {
  return pick < 0.34 ? u_palette[1] : pick < 0.67 ? u_palette[2] : u_palette[3];
}

vec3 rain(vec2 uv, float aspect) {
  vec3 light = vec3(0.0);
  for (int i = 0; i < 4; i++) {
    float depth = float(i);
    float columns = 38.0 + depth * 26.0;
    vec2 p = vec2((uv.x + uv.y * 0.06) * aspect * columns, uv.y);
    float column = floor(p.x);
    float r = hash(vec2(column, depth * 7.0));
    float speed = 0.55 + r * 0.7 + depth * 0.12;
    float y = p.y * (1.2 + depth * 0.4) + u_time * speed + r * 17.0;
    float drop = hash(vec2(column, floor(y) + depth * 31.0));
    float tail = fract(y);
    float streak = smoothstep(0.0, 0.03, tail) * exp(-tail * 9.0);
    float thin = exp(-pow((fract(p.x) - 0.5) * 7.0, 2.0));
    light += neon(drop) * streak * thin * step(1.0 - p_density, drop) / (1.0 + depth * 0.45);
  }
  return light;
}

vec4 effect(vec2 uv) {
  float aspect = u_resolution.x / u_resolution.y;
  float horizon = 0.26;
  vec3 light;
  if (uv.y > horizon) {
    light = rain(uv, aspect);
  } else {
    // Puddle: mirrored rain, bent by rings that start on each beat.
    float depth = (horizon - uv.y) / horizon;
    vec2 p = vec2((uv.x - 0.5) * aspect, depth * 0.35);
    float rings = sin(length(p * vec2(1.0, 3.0)) * 60.0 - u_time * 9.0);
    vec2 bend = vec2(rings * 0.012, rings * 0.03) * p_ripple;
    light = rain(vec2(uv.x, horizon + depth * 0.6) + bend, aspect) * (0.75 - depth * 0.45);
    light += neon(fract(uv.x * 1.7)) * max(rings, 0.0) * p_ripple * 0.1 * (1.0 - depth);
  }
  float haze = exp(-abs(uv.y - horizon) * 7.0);
  vec3 sign_color = mix(u_palette[1], u_palette[2], smoothstep(0.2, 0.8, uv.x + 0.2 * sin(u_time * 0.2)));
  light += sign_color * haze * (0.1 + 0.4 * p_glow);
  return vec4(light * (0.7 + 0.6 * p_glow), 1.0);
}
