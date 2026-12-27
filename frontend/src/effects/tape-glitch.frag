uniform float p_tear;
uniform float p_split;
uniform float p_lines;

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

/** The picture behind the effect, or a test card if there is none. */
vec3 card(vec2 uv) {
  vec4 picture = texture(u_image, uv);
  float bar = floor(clamp(uv.x, 0.0, 0.999) * 7.0);
  float loud = texture(u_spectrum, vec2(0.04 + bar * 0.11, 0.5)).r;
  vec3 tint = mod(bar, 3.0) < 1.0 ? u_palette[1] : mod(bar, 3.0) < 2.0 ? u_palette[2] : u_palette[3];
  vec3 color = mix(u_palette[0], tint, 0.12 + 0.75 * smoothstep(0.02, 0.0, uv.y - 0.12 - 0.75 * loud));
  return mix(color, picture.rgb, picture.a);
}

vec4 effect(vec2 uv) {
  // Slow enough that the jumps are no flicker.
  float slot = floor(u_time * 5.0);
  float row = floor(uv.y * 26.0);
  float torn = step(1.0 - 0.45 * p_tear, hash(vec2(row, slot)));
  float shift = (hash(vec2(row + 40.0, slot)) - 0.5) * 0.3 * torn * p_tear;
  float roll = exp(-pow((fract(uv.y + u_time * 0.09) - 0.5) * 16.0, 2.0));
  shift += roll * (noise(vec2(uv.y * 60.0, u_time * 6.0)) - 0.5) * (0.02 + 0.06 * p_tear);
  shift += (noise(vec2(uv.y * 7.0, u_time * 1.3)) - 0.5) * 0.012;

  vec2 at = vec2(uv.x + shift, uv.y);
  vec2 apart = vec2(0.002 + 0.022 * p_split, 0.0);
  vec3 color = vec3(card(at + apart).r, card(at).g, card(at - apart).b);

  vec2 block = floor(vec2(uv.x * 11.0, uv.y * 15.0));
  float broken = step(1.0 - 0.1 * p_tear, hash(block + slot * 3.7));
  vec3 tint = hash(block + 70.0) < 0.5 ? u_palette[1] : u_palette[2];
  color = mix(color, tint, broken * 0.65);

  float line = 0.5 + 0.5 * sin(uv.y * 240.0 * 3.14159);
  color *= 1.0 - 0.4 * p_lines * line;
  color += u_palette[4] * roll * 0.07;
  color += (hash(floor(uv * vec2(320.0, 180.0)) + fract(u_time) * 91.0) - 0.5) * 0.12 * p_lines;
  return vec4(clamp(color, 0.0, 1.0), 1.0);
}
