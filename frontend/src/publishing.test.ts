import assert from 'node:assert/strict';
import { test } from 'node:test';
import { plainLyrics, tagsLength, youtubeDescription } from './publishing.ts';

const LYRICS = '[Intro]\n[00:01.00] First line\n[00:02.50][Soft] I <3 you\n\n\n[Chorus]\nLoud';

const project = (youtube = {}) => ({
  publishing: {
    artist: '', style: 'secret style', about: 'secret notes', from_lyrics: true, language: 'English', links: 'https://example.com',
    youtube: { title: 'T', description: 'About it. ', tags: '', hashtags: '#pop', lyrics: false, rights: true, ...youtube },
  },
  lyrics: { enabled: true, text: LYRICS, offset: 0, fade: 0 } as never,
  rights: { copyright: '© Me', license: 'CC BY 4.0', ai: 'created' as const },
});

test('lyrics lose times and tags but keep their verses', () => {
  assert.equal(plainLyrics(LYRICS), 'First line\nI <3 you\n\nLoud');
  assert.equal(plainLyrics('[Chorus]\n'), '');
});

test('the description puts links, rights and hashtags below the text', () => {
  assert.equal(youtubeDescription(project()), 'About it.\n\nhttps://example.com\n\n© Me\nLicense: CC BY 4.0\nCreated by AI\n\n#pop');
});

test('lyrics are only added on request and without characters that YouTube refuses', () => {
  const text = youtubeDescription(project({ lyrics: true, rights: false, hashtags: '' }));
  assert.equal(text, 'About it.\n\nhttps://example.com\n\nLyrics:\nFirst line\nI ‹3 you\n\nLoud');
});

test('tags are counted like YouTube does', () => {
  assert.equal(tagsLength(''), 0);
  assert.equal(tagsLength('pop, indie rock,'), 3 + 1 + 12);
});
