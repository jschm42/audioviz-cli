/** Mirrors ProviderBody in clipweaver/studio/providers.py. */
export interface Setup {
  name: string;
  base_url: string;
  model: string;
  input_price: number;
  output_price: number;
  images: boolean;
}

export interface Provider extends Setup {
  id: string;
  fixed: boolean;
  env_name: string;
  key_source: 'file' | 'environment' | '';
}

export interface Overview {
  envPath: string;
  active: string;
  providers: Provider[];
}

export const PROVIDERS_URL = '/api/admin/providers';

export const EMPTY_SETUP: Setup = { name: '', base_url: '', model: '', input_price: 0, output_price: 0, images: true };

export const setupOf = ({ name, base_url, model, input_price, output_price, images }: Setup): Setup =>
  ({ name, base_url, model, input_price, output_price, images });
