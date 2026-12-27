import { fileUrl } from './api';

export interface BundledFont {
  /** Name of the folder in `fonts/`, and `builtin/<id>` in a project. */
  id: string;
  name: string;
  /** What it suits. */
  music: string;
  /** Range of a font that brings its own bold letters. The browser thickens all others. */
  weight?: string;
}

/** Fonts from Google Fonts, unchanged. Their licenses are next to them and in the About dialog. */
export const FONTS: BundledFont[] = [
  { id: 'audiowide', name: 'Audiowide', music: 'synthwave, trance' },
  { id: 'bebas-neue', name: 'Bebas Neue', music: 'pop, hip-hop' },
  { id: 'cinzel', name: 'Cinzel', music: 'soundtrack, epic', weight: '400 900' },
  { id: 'great-vibes', name: 'Great Vibes', music: 'ballad, classical' },
  { id: 'limelight', name: 'Limelight', music: 'jazz, swing' },
  { id: 'metal-mania', name: 'Metal Mania', music: 'metal, hard rock' },
  { id: 'orbitron', name: 'Orbitron', music: 'techno, electronic', weight: '400 900' },
  { id: 'permanent-marker', name: 'Permanent Marker', music: 'rap, punk' },
  { id: 'press-start-2p', name: 'Press Start 2P', music: 'chiptune' },
  { id: 'righteous', name: 'Righteous', music: 'funk, disco' },
  { id: 'rye', name: 'Rye', music: 'country, blues' },
  { id: 'special-elite', name: 'Special Elite', music: 'indie, singer-songwriter' },
];

const PREFIX = 'builtin/';
const urls = import.meta.glob<string>('./fonts/*/*.ttf', { query: '?url', import: 'default', eager: true });

export const fontPath = (font: BundledFont) => PREFIX + font.id;
export const bundledFont = (path: string | null) => FONTS.find((font) => fontPath(font) === path);

/** Where to load a font from: the app or the folder of the project. */
export function fontSource(projectId: string, path: string): { url: string; weight?: string } {
  if (!path.startsWith(PREFIX)) return { url: fileUrl(projectId, path) };
  const font = bundledFont(path);
  if (!font) throw new Error(`This version has no font named ${path.slice(PREFIX.length)}. Please choose another font.`);
  const file = Object.keys(urls).find((key) => key.startsWith(`./fonts/${font.id}/`))!;
  return { url: urls[file], weight: font.weight };
}
