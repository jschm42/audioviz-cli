uniform float p_mirrors;
uniform float p_zoom;
uniform float p_picture;

const float TAU = 6.2831853;

mat2 turn(float angle) {
  float c = cos(angle);
  float s = sin(angle);
  return mat2(c, -s, s, c);
}

vec4 effect(vec2 uv) {
  vec2 p = (uv - 0.5) * u_resolution / min(u_resolution.x, u_resolution.y);
  float slice = TAU / floor(p_mirrors + 0.5);
  float dist = length(p);
  float angle = atan(p.y, p.x) + u_time * 0.06;
  angle = abs(mod(angle, slice) - slice * 0.5);
  vec2 folded = dist * vec2(cos(angle), sin(angle));

  vec2 q = folded * (3.4 - 1.6 * p_zoom);
  vec3 color = u_palette[0];
  for (int i = 0; i < 5; i++) {
    float k = float(i);
    q = abs(q) - vec2(0.52, 0.31) - 0.08 * sin(u_time * 0.17 + k);
    q *= turn(0.7 + 0.22 * sin(u_time * 0.11 + k * 1.7));
    q *= 1.22;
    float loud = texture(u_spectrum, vec2(0.05 + k * 0.17, 0.5)).r;
    float shape = min(abs(q.x), abs(length(q) - 0.45));
    vec3 tint = i % 3 == 0 ? u_palette[1] : i % 3 == 1 ? u_palette[2] : u_palette[3];
    color += tint * (0.022 / (shape + 0.03)) * (0.55 + 0.6 * loud);
    color = mix(color, tint * 0.75, 0.16 * step(q.x * q.y, 0.0));
  }
  color = mix(color, u_palette[4], smoothstep(0.035, 0.0, dist) * 0.8);

  // Mirrored at its borders, so that every place shows a part of the picture.
  vec2 at = folded * turn(u_time * 0.05) * (1.1 - 0.4 * p_zoom) + 0.5 + 0.12 * vec2(sin(u_time * 0.13), cos(u_time * 0.1));
  vec4 picture = texture(u_image, 1.0 - abs(1.0 - mod(at, 2.0)));
  color = mix(color, picture.rgb * 0.5 + color * 0.75, p_picture * picture.a);
  return vec4(clamp(color, 0.0, 1.0), 1.0);
}
