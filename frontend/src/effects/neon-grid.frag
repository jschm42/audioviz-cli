uniform float p_speed;
uniform float p_sun;
uniform float p_mountains;

const float HORIZON = 0.4;

float loudness(float x) {
  float at = clamp(x, 0.0, 1.0) * 47.0;
  int i = int(at);
  float a = texelFetch(u_spectrum, ivec2(i, 0), 0).r;
  float b = texelFetch(u_spectrum, ivec2(i + 1, 0), 0).r;
  return mix(a, b, smoothstep(0.0, 1.0, fract(at)));
}

vec3 sky(vec2 p) {
  float up = p.y - HORIZON;
  vec3 color = mix(u_palette[3] * 0.55, u_palette[0], smoothstep(0.0, 0.5, up));
  vec2 to_sun = p - vec2(0.0, HORIZON + 0.2);
  float dist = length(to_sun);
  float radius = 0.17 + 0.07 * p_sun;
  float stripes = smoothstep(-0.12, 0.12, sin(to_sun.y * 130.0) + 0.75 + to_sun.y * 11.0);
  vec3 face = mix(u_palette[1], u_palette[4], smoothstep(-radius, radius, to_sun.y));
  color += u_palette[1] * exp(-max(dist - radius, 0.0) * 9.0) * (0.2 + 0.4 * p_sun);
  color = mix(color, face, smoothstep(radius + 0.003, radius - 0.003, dist) * stripes);

  // The spectrum, low notes at the edges, leaves the sun free in the middle.
  float side = abs(p.x);
  float peak = p_mountains * (0.05 + 0.3 * loudness(1.0 - side * 1.05)) * smoothstep(0.08, 0.5, side);
  color = mix(color, u_palette[0], smoothstep(peak + 0.002, peak - 0.002, up));
  return color + u_palette[2] * exp(-abs(up - peak) * 220.0) * 0.9;
}

vec3 ground(vec2 p) {
  float depth = 0.22 / (HORIZON - p.y + 0.004);
  vec2 at = vec2(p.x * depth * 2.4, depth + u_time * p_speed);
  vec2 away = abs(fract(at) - 0.5);
  // Wider lines in the distance instead of flickering ones.
  float width = 0.018 + depth * 0.006;
  vec2 lines = smoothstep(vec2(width * 1.6), vec2(0.0), 0.5 - away) + 0.25 * exp((away - 0.5) * 14.0);
  float fade = exp(-depth * 0.11);
  vec3 color = mix(u_palette[3] * 0.4, u_palette[0], fade);
  return color + u_palette[2] * max(lines.x, lines.y) * fade * (0.75 + 0.35 * p_sun);
}

vec4 effect(vec2 uv) {
  vec2 p = vec2((uv.x - 0.5) * u_resolution.x / u_resolution.y, uv.y);
  vec3 color = p.y > HORIZON ? sky(p) : ground(p);
  color += u_palette[1] * exp(-abs(p.y - HORIZON) * 40.0) * 0.45;
  return vec4(clamp(color, 0.0, 1.0), 1.0);
}
