export const SETTINGS_URL = '/api/settings';

/** Mirrors SettingsBody in clipweaver/studio/settings.py. */
export interface Values {
  ffmpeg: string;
  ffprobe: string;
  cover_images_dir: string;
  ttf_fonts_dir: string;
  project_root_dir: string;
  studio_ai_limit_usd: number;
}

/** Mirrors Studio.settings in clipweaver/studio/settings.py. */
export interface Settings {
  values: Values;
  configPath: string;
  projectsRoot: string;
  rootIsFixed: boolean;
  ffmpegFound: boolean;
}
