export const PROFILES_URL = '/api/profiles';

/** Mirrors ProjectProfile in clipweaver/studio/project_profiles.py. */
export interface ProjectProfile {
  id: string;
  name: string;
}
