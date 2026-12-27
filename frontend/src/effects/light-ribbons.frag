uniform float p_swing;
uniform float p_width;
uniform float p_glow;

const int RIBBONS = 6;

float wave(float x) {
  float at = clamp(x, 0.0, 1.0) * 126.0;
  int i = int(at);
  float a = texelFetch(u_waveform, ivec2(i, 0), 0).r;
  float b = texelFetch(u_waveform, ivec2(i + 1, 0), 0).r;
  return mix(a, b, smoothstep(0.0, 1.0, fract(at)));
}

vec4 effect(vec2 uv) {
  float x = uv.x;
  float calm = smoothstep(0.0, 0.25, x) * smoothstep(1.0, 0.75, x);
  float sound = wave(x) * 0.13 * p_swing;
  vec3 light = vec3(0.0);
  for (int i = 0; i < RIBBONS; i++) {
    float k = float(i) / float(RIBBONS - 1);
    float loud = texture(u_spectrum, vec2(0.03 + 0.6 * k, 0.5)).r;
    float drift = sin(x * (3.0 + 2.0 * k) + u_time * (0.35 + 0.22 * k) + k * 9.0);
    drift += 0.5 * sin(x * (7.0 - 3.0 * k) - u_time * (0.27 + 0.15 * k) + k * 4.0);
    float swing = 0.06 + 0.12 * p_swing * (0.35 + loud);
    float y = 0.5 + (k - 0.5) * 0.22 + drift * swing * (0.4 + 0.6 * calm) + sound * (1.0 - k * 0.6) * calm;

    // Wide on one side of the line and sharp on the other, like a folded cloth.
    float away = uv.y - y;
    float cloth = exp(-max(away, 0.0) / (0.02 + 0.13 * p_width)) * smoothstep(-0.004, 0.002, away);
    float thread = exp(-abs(away) * 420.0);
    vec3 tint = k < 0.5 ? mix(u_palette[1], u_palette[2], k * 2.0) : mix(u_palette[2], u_palette[3], k * 2.0 - 1.0);
    light += tint * cloth * (0.16 + 0.3 * p_glow) * (0.6 + loud);
    light += mix(tint, u_palette[4], 0.5) * thread * (0.5 + 0.5 * p_glow);
  }
  return vec4(light, 1.0);
}
