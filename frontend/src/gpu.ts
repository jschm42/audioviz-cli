import * as THREE from 'three';

const VERTEX = `
in vec3 position;
out vec2 v_uv;
void main() {
  v_uv = position.xy * 0.5 + 0.5;
  gl_Position = vec4(position.xy, 0.0, 1.0);
}`;

/** Draws a fullscreen material; null is the canvas. */
export type Draw = (material: THREE.Material, target: THREE.WebGLRenderTarget | null) => void;

export function fullscreenMaterial(fragmentShader: string, uniforms: THREE.RawShaderMaterial['uniforms']) {
  return new THREE.RawShaderMaterial({
    glslVersion: THREE.GLSL3,
    vertexShader: VERTEX,
    fragmentShader,
    uniforms,
    depthTest: false,
    depthWrite: false,
    blending: THREE.NoBlending,
  });
}

export function emptyTexture(): THREE.DataTexture {
  const texture = new THREE.DataTexture(new Uint8Array(4), 1, 1);
  texture.needsUpdate = true;
  return texture;
}

export function dataRow(length: number, format: THREE.PixelFormat = THREE.RedFormat): THREE.DataTexture {
  // Half floats would need conversion; linear filtering of 32-bit floats is an extension.
  const channels = format === THREE.RGFormat ? 2 : 1;
  const texture = new THREE.DataTexture(new Float32Array(length * channels), length, 1, format, THREE.FloatType);
  texture.minFilter = texture.magFilter = THREE.NearestFilter;
  return texture;
}

export function hexToVector(hex: string): THREE.Vector3 {
  const value = parseInt(hex.slice(1), 16);
  return new THREE.Vector3((value >> 16) / 255, ((value >> 8) & 255) / 255, (value & 255) / 255);
}
