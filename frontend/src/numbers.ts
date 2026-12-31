/** Rounds away what computers add to decimal numbers, but keeps values that are finer than `step`. */
export function withoutNoise(value: number, step: number): number {
  const digits = Math.max(0, Math.ceil(-Math.log10(step))) + 2;
  return Number(value.toFixed(Math.min(digits, 20)));
}
