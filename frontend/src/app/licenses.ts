/** Packages that are part of the built frontend. Their licenses ask for the text to come along. */
const BUNDLED = [
  { name: 'mediabunny', url: 'https://mediabunny.dev/' },
  { name: 'tailwindcss', url: 'https://tailwindcss.com/' },
  { name: 'three', url: 'https://threejs.org/' },
  { name: 'vue', url: 'https://vuejs.org/' },
];

/** The first fields mirror Package in clipweaver/studio/about.py. */
export interface Package {
  name: string;
  version: string;
  license: string;
  url: string;
  text?: string;
}

// The names have to be written out here, because Vite reads them when it builds.
const texts = import.meta.glob<string>('/node_modules/{mediabunny,tailwindcss,three,vue}/LICENSE', { query: '?raw', import: 'default', eager: true });
const infos = import.meta.glob<{ version: string; license: string }>('/node_modules/{mediabunny,tailwindcss,three,vue}/package.json', { import: 'default', eager: true });

export const bundledPackages: Package[] = BUNDLED.map(({ name, url }) => {
  const { version, license } = infos[`/node_modules/${name}/package.json`];
  return { name, url, version, license, text: texts[`/node_modules/${name}/LICENSE`] };
});
