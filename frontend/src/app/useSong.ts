import { ref, shallowRef, watch, type Ref } from 'vue';
import { api } from '../api';
import type { LyricLine, Project } from '../project';
import type { Song } from './sceneWorker';
import { messageOf } from './useAction';

const TYPING_MS = 250;

/** The measured song of the project, or null while there is none. */
export function useSong(id: string, project: Ref<Project | null>, flush: () => Promise<void>) {
  const song = shallowRef<Song | null>(null);
  const songState = ref('');
  watch([() => project.value?.audio, () => project.value?.canvas.fps], async ([audio, fps], _, onCleanup) => {
    let active = true;
    onCleanup(() => { active = false; });
    song.value = null;
    songState.value = audio ? 'Song wird analysiert …' : '';
    if (!audio) return;
    try {
      await flush(); // the server reads the song from the saved project
      const info = await api.get<Song['info']>(`/api/projects/${id}/song?fps=${fps}`);
      const analysis = new Float32Array(await api.bytes(`/api/projects/${id}/analysis?fps=${fps}`));
      if (!active) return;
      song.value = { info, analysis };
      songState.value = '';
    } catch (error) {
      if (active) songState.value = messageOf(error);
    }
  }, { immediate: true });
  return { song, songState };
}

/** The lyrics with times, guessed by the server where the text has none. */
export function useLyricLines(project: Ref<Project | null>, song: Ref<Song | null>) {
  const lines = shallowRef<LyricLine[]>([]);
  const synced = ref(true);
  watch([() => project.value?.lyrics.text ?? '', () => song.value?.info.duration ?? 0], ([text, duration], _, onCleanup) => {
    if (!text.trim() || !duration) {
      lines.value = [];
      synced.value = true;
      return;
    }
    let active = true;
    const timer = setTimeout(async () => {
      const result = await api.post<{ lines: LyricLine[]; synced: boolean }>('/api/lyrics/lines', { text, duration }).catch(() => null);
      if (!active || !result) return;
      lines.value = result.lines;
      synced.value = result.synced;
    }, TYPING_MS);
    onCleanup(() => {
      active = false;
      clearTimeout(timer);
    });
  }, { immediate: true });
  return { lines, synced };
}
