import { onScopeDispose, ref, shallowRef, type Ref } from 'vue';
import { api, fileUrl } from '../api';
import { developEffect, probe, testCover, type Outcome, type Reply } from '../develop';
import type { Effect } from '../effects';
import type { Project } from '../project';
import type { Song } from './sceneWorker';
import { messageOf } from './useAction';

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
export function useGenerator(projectId: string, project: Ref<Project | null>, song: Ref<Song | null>) {
  // Shallow, because the effects are sent to workers.
  const variants = shallowRef<Variant[]>([]);
  const running = ref(false);
  const problem = ref('');
  let run = 0; // a higher number makes older runs stop at their next step
  onScopeDispose(() => { run++; });

  const cancel = () => {
    run++;
    running.value = false;
    variants.value = variants.value.map((v) => (v.outcome || v.problem ? v : { ...v, problem: 'Abgebrochen' }));
  };

  const start = async (order: Order) => {
    if (!song.value || !project.value) return;
    const usedSong = song.value;
    const [clip] = project.value.background.clips;
    const mine = ++run;
    const check = () => { if (run !== mine) throw new Cancelled(); };
    running.value = true;
    problem.value = '';
    variants.value = [];
    try {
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
      variants.value = started;
      await Promise.all(started.map((variant) => develop(variant, order, usedSong, cover, check)));
    } catch (error) {
      if (!(error instanceof Cancelled) && run === mine) problem.value = messageOf(error);
    } finally {
      if (run === mine) running.value = false;
    }
  };

  const develop = async (variant: Variant, order: Order, usedSong: Song, cover: ImageBitmap, check: () => void) => {
    const update = (values: Partial<Variant>) => {
      variants.value = variants.value.map((v) => (v.key === variant.key ? { ...v, ...values } : v));
    };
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
        probe: (effect) => probe({ effect, cover, ...usedSong }),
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
