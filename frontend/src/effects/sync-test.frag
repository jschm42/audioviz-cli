vec4 effect(vec2 uv) {
  return vec4(u_palette[4] * step(0.99, u_beat), 1.0);
}
