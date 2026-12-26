import { useCallback, useEffect, useRef, useState } from 'react';
import { api } from '../api';
import type { Project } from '../project';
import { messageOf } from './fields';

const SAVE_DELAY_MS = 500;

export type Change = (edit: (draft: Project) => void) => void;

/** Loads a project and saves every change by itself. */
export function useProject(id: string) {
  const [project, setProject] = useState<Project | null>(null);
  const [saveState, setSaveState] = useState<'saved' | 'saving' | 'failed'>('saved');
  const [problem, setProblem] = useState('');
  const current = useRef<Project | null>(null);
  const unsaved = useRef(false);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  const running = useRef<Promise<void>>(Promise.resolve());

  /** Resolves when the server knows the current state; throws if it refuses it. */
  const flush = useCallback((): Promise<void> => {
    clearTimeout(timer.current);
    running.current = running.current.catch(() => undefined).then(async () => {
      if (!unsaved.current || !current.current) return;
      unsaved.current = false;
      try {
        await api.put(`/api/projects/${id}`, current.current);
        if (!unsaved.current) setSaveState('saved');
        setProblem('');
      } catch (error) {
        unsaved.current = true;
        setSaveState('failed');
        setProblem(messageOf(error));
        throw error;
      }
    });
    return running.current;
  }, [id]);

  const change: Change = useCallback((edit) => {
    if (!current.current) return;
    const next = structuredClone(current.current);
    edit(next);
    current.current = next;
    unsaved.current = true;
    setProject(next);
    setSaveState('saving');
    clearTimeout(timer.current);
    timer.current = setTimeout(() => flush().catch(() => undefined), SAVE_DELAY_MS);
  }, [flush]);

  useEffect(() => {
    let active = true;
    api.get<Project>(`/api/projects/${id}`).then(
      (loaded) => {
        if (!active) return;
        current.current = loaded;
        setProject(loaded);
      },
      (error) => active && setProblem(messageOf(error)),
    );
    const warn = (event: BeforeUnloadEvent) => {
      if (!unsaved.current) return;
      flush().catch(() => undefined);
      event.preventDefault();
    };
    addEventListener('beforeunload', warn);
    return () => {
      active = false;
      removeEventListener('beforeunload', warn);
      flush().catch(() => undefined);
    };
  }, [id, flush]);

  return { project, change, flush, saveState, problem };
}
