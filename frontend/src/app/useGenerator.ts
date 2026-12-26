import { useCallback, useEffect, useRef, useState } from 'react';
import { api, fileUrl } from '../api';
import { developEffect, probe, testCover, type Outcome, type Reply } from '../develop';
import type { Effect } from '../effects';
import type { Project } from '../project';
import { messageOf } from './fields';
import type { Song } from './sceneWorker';

export interface Order {
  wish: string;
  count: number;
  /** Set to change an effect instead of inventing one. */
  effect: Effect | null;
  review: boolean;
  ownPicture: boolean;
}

export interface Variant {
  key: string;
  direction: string;
  step: string;
  cost: number;
  outcome: Outcome | null;
  problem: string;
}

type PaidReply = Reply & { session: string; cost: number };

class Cancelled extends Error {}

/** Lives in the editor, so that effects keep growing while another section is open. */
export function useGenerator(projectId: string, project: Project | null, song: Song | null) {
  const [variants, setVariants] = useState<Variant[]>([]);
  const [running, setRunning] = useState(false);
  const [problem, setProblem] = useState('');
  const run = useRef(0); // a higher number makes older runs stop at their next step
  useEffect(() => () => { run.current++; }, []);

  const cancel = useCallback(() => {
    run.current++;
    setRunning(false);
    setVariants((all) => all.map((v) => (v.outcome || v.problem ? v : { ...v, problem: 'Abgebrochen' })));
  }, []);

  const start = async (order: Order) => {
    if (!song || !project) return;
    const mine = ++run.current;
    const check = () => { if (run.current !== mine) throw new Cancelled(); };
    setRunning(true);
    setProblem('');
    setVariants([]);
    try {
      const [clip] = project.background.clips;
      const cover = order.ownPicture && clip
        ? await (await import('../background')).stillOf(fileUrl(projectId, clip.src), clip.src)
        : await testCover();
      let directions = [''];
      if (order.count > 1) {
        const body = { wish: order.wish, count: order.count };
        directions = (await api.post<{ directions: string[] }>('/api/ai/directions', body)).directions;
      }
      check();
      const started = directions.map((direction): Variant => (
        { key: crypto.randomUUID(), direction, step: 'Wartet', cost: 0, outcome: null, problem: '' }
      ));
      setVariants(started);
      await Promise.all(started.map((variant) => develop(variant, order, song, cover, check)));
    } catch (error) {
      if (!(error instanceof Cancelled) && run.current === mine) setProblem(messageOf(error));
    } finally {
      if (run.current === mine) setRunning(false);
    }
  };

  const develop = async (variant: Variant, order: Order, song: Song, cover: ImageBitmap, check: () => void) => {
    const update = (values: Partial<Variant>) =>
      setVariants((all) => all.map((v) => (v.key === variant.key ? { ...v, ...values } : v)));
    let session = '';
    let cost = 0;
    const ask = async (url: string, body: unknown): Promise<Reply> => {
      check();
      const reply = await api.post<PaidReply>(url, body);
      session = reply.session;
      cost += reply.cost;
      update({ cost });
      check();
      return reply;
    };
    const wish = variant.direction ? `${order.wish}\n\nRichtung: ${variant.direction}` : order.wish;
    try {
      const outcome = await developEffect({
        write: () => ask('/api/ai/effects', { wish, effect: order.effect }),
        repair: (error) => ask(`/api/ai/effects/${session}/repair`, { error }),
        review: order.review
          ? (stills, findings) => ask(`/api/ai/effects/${session}/review`, { stills, findings })
          : undefined,
        probe: (effect) => probe({ effect, cover, ...song }),
        onStep: (step) => update({ step }),
      });
      check();
      if (outcome.effect) {
        const entry = await api.post<{ effect: Effect }>('/api/effects', {
          effect: outcome.effect, prompt: wish, comment: outcome.comment, cost,
          thumbnail: outcome.report?.stills[1]?.[1] ?? '',
        });
        outcome.effect = entry.effect; // the library gives it its own id
      }
      update({ outcome });
    } catch (error) {
      if (!(error instanceof Cancelled)) update({ problem: messageOf(error) });
    }
  };

  return { variants, running, problem, start, cancel };
}

export type Generator = ReturnType<typeof useGenerator>;
