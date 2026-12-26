interface Measured {
  integrated: number;
  true_peak: number;
  lra: number;
  integrated_ok: boolean;
  true_peak_ok: boolean;
  lra_ok: boolean;
}

export interface MasteringReport {
  wav: string;
  mp3: string;
  before: Measured;
  after: Measured;
}
