import { api } from '../api';

export type Kind = 'audio' | 'background' | 'image' | 'font';

export const ACCEPT: Record<Kind, string> = {
  audio: '.wav,.mp3,.flac,.m4a,.ogg,.aac',
  background: '.png,.jpg,.jpeg,.webp,.mp4,.m4v,.mov,.webm,.mkv',
  image: '.png,.jpg,.jpeg,.webp',
  font: '.ttf,.otf,.woff2',
};

/** Copies a file from this computer into the project and returns its path there. */
export async function uploadFile(id: string, kind: Kind, file: File): Promise<string> {
  const url = `/api/projects/${id}/upload/${kind}?name=${encodeURIComponent(file.name)}`;
  return (await api.upload<{ path: string }>(url, file)).path;
}

/** The same for a file from the folder named in the settings. */
export async function copyShared(id: string, kind: Kind, name: string): Promise<string> {
  return (await api.post<{ path: string }>(`/api/projects/${id}/shared`, { kind, name })).path;
}
