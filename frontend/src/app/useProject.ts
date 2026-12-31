import { inject, onScopeDispose, provide, ref, watch, type InjectionKey } from 'vue';
import { api } from '../api';
import type { Project } from '../project';
import { session } from './session';
import { messageOf } from './useAction';

const SAVE_DELAY_MS = 500;

/** A copy without Vue's proxies, which workers and `structuredClone` refuse. */
export const plain = <T>(value: T): T => JSON.parse(JSON.stringify(value));

/** Loads a project and saves every change by itself. */
export function useProject(id: string) {
  const project = ref<Project | null>(null);
  const saveState = ref<'saved' | 'saving' | 'failed'>('saved');
  const problem = ref('');
  let unsaved = false;
  let active = true;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let running = Promise.resolve();

  /** Resolves when the server knows the current state; throws if it refuses it. */
  const flush = (): Promise<void> => {
    clearTimeout(timer);
    running = running.catch(() => undefined).then(async () => {
      if (!unsaved || !project.value) return;
      unsaved = false;
      try {
        await api.put(`/api/projects/${id}`, project.value);
        if (!unsaved) saveState.value = 'saved';
        problem.value = '';
      } catch (error) {
        unsaved = true;
        saveState.value = 'failed';
        problem.value = messageOf(error);
        throw error;
      }
    });
    return running;
  };

  const load = async () => {
    try {
      const loaded = await api.get<Project>(`/api/projects/${id}`);
      if (!active) return;
      project.value = loaded;
      // Synchronous, so that a flush right after a change already includes it.
      watch(project, () => {
        unsaved = true;
        saveState.value = 'saving';
        clearTimeout(timer);
        timer = setTimeout(() => flush().catch(() => undefined), SAVE_DELAY_MS);
      }, { deep: true, flush: 'sync' });
    } catch (error) {
      problem.value = messageOf(error);
    }
  };
  load();

  // What could not be saved after the session had ended is saved after signing in again.
  watch(() => session.value?.user, (user) => { if (user) flush().catch(() => undefined); });

  const warn = (event: BeforeUnloadEvent) => {
    if (!unsaved) return;
    flush().catch(() => undefined);
    event.preventDefault();
  };
  addEventListener('beforeunload', warn);
  onScopeDispose(() => {
    active = false;
    removeEventListener('beforeunload', warn);
    flush().catch(() => undefined);
  });

  return { project, flush, saveState, problem };
}

interface OpenProject {
  id: string;
  /** Can be changed directly, it is saved by itself. */
  readonly project: Project;
  flush: () => Promise<void>;
}

const KEY: InjectionKey<OpenProject> = Symbol('project');

export const provideProject = (open: OpenProject) => provide(KEY, open);

/** The project of the editor around this component. */
export function useOpenProject(): OpenProject {
  const open = inject(KEY);
  if (!open) throw new Error('Only works inside the editor');
  return open;
}
