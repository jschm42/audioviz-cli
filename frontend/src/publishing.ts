import type { Project } from './project';

/** Limits of https://developers.google.com/youtube/data/reference/rest/v3/videos */
export const YOUTUBE = { title: 100, description: 5000, tags: 500 } as const;

export const AI_NOTES = [
  ['none', 'No note'],
  ['edited', 'Created with the help of AI'],
  ['created', 'Created by AI'],
] as const;

/** YouTube refuses texts with angle brackets, which lyrics may contain. */
export const withoutBrackets = (text: string) => text.replaceAll('<', '‹').replaceAll('>', '›');

/** The words alone: no times and no tags such as [Chorus], verses stay apart. */
export function plainLyrics(text: string): string {
  const kept = text.split(/\r?\n/).flatMap((row) => {
    const words = row.replace(/\[[^\]]*\]/g, '').trim();
    // A line with only a tag disappears, an empty one separates verses.
    return words || !row.trim() ? [words] : [];
  });
  return kept.join('\n').replace(/\n{3,}/g, '\n\n').trim();
}

function rightsText({ copyright, license, ai }: Project['rights']): string {
  const note = ai === 'none' ? '' : AI_NOTES.find(([key]) => key === ai)![1];
  return [copyright.trim(), license.trim() && `License: ${license.trim()}`, note].filter(Boolean).join('\n');
}

/** What belongs into the description field of YouTube. */
export function youtubeDescription({ publishing, lyrics, rights }: Pick<Project, 'publishing' | 'lyrics' | 'rights'>): string {
  const { youtube, links } = publishing;
  const words = youtube.lyrics ? plainLyrics(lyrics.text) : '';
  const parts = [
    youtube.description, links, words && `Lyrics:\n${words}`, youtube.rights ? rightsText(rights) : '', youtube.hashtags,
  ];
  return withoutBrackets(parts.map((part) => part.trim()).filter(Boolean).join('\n\n'));
}

/** How YouTube counts tags: with commas, and with quotes around tags that contain spaces. */
export function tagsLength(tags: string): number {
  const list = tags.split(',').map((tag) => tag.trim()).filter(Boolean);
  return list.reduce((sum, tag) => sum + tag.length + (/\s/.test(tag) ? 2 : 0), Math.max(0, list.length - 1));
}
