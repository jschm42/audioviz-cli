/** Mirrors the answer of /api/ai. */
export interface AiStatus {
  provider: string;
  images: boolean;
  model: string;
  spent: number;
  limit: number;
  ready: boolean;
  message: string;
}

export const dollars = (value: number) => `${value.toLocaleString('de', { minimumFractionDigits: 2, maximumFractionDigits: 2 })} $`;
