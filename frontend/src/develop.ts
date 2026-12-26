import { NoAnswer } from './api';
import type { Effect } from './effects';
import type { ProbeAnswer, ProbeReport, ProbeRequest } from './probe';

const MAX_REPAIRS = 2;
const PROBE_TIMEOUT_MS = 60_000;

export interface Reply {
  comment: string;
  effect: Effect | null;
  problems: string[];
}

export interface Outcome {
  status: 'works' | 'unusable' | 'no_answer';
  first_try: boolean;
  repairs: number;
  first_error: string;
  review: '' | 'kept' | 'changed' | 'change_broke' | 'failed';
  findings_before: string[];
  comment: string;
  effect: Effect | null;
  report: ProbeReport | null;
}

export interface Development {
  write: () => Promise<Reply>;
  repair: (error: string) => Promise<Reply>;
  /** Left out if Claude should not look at the pictures. */
  review?: (stills: ProbeReport['stills'], findings: string[]) => Promise<Reply>;
  probe: (effect: Effect) => Promise<ProbeAnswer>;
  onStep: (step: string) => void;
}

/**
 * Lets Claude write one effect: compile and measure it, send errors back, show Claude the result.
 * Throws only for problems that are not about the effect, such as a lost connection.
 */
export async function developEffect({ write, repair, review, probe, onStep }: Development): Promise<Outcome> {
  const outcome: Outcome = {
    status: 'no_answer', first_try: false, repairs: 0, first_error: '', review: '',
    findings_before: [], comment: '', effect: null, report: null,
  };
  const check = async (reply: Reply): Promise<ProbeAnswer> => {
    if (!reply.effect) return { error: 'The reply contains no effect.' };
    return reply.problems.length ? { error: reply.problems.join('\n') } : probe(reply.effect);
  };
  try {
    onStep('Claude schreibt den Shader …');
    let reply = await write();
    outcome.status = 'unusable';
    onStep('Wird geprüft …');
    let answer = await check(reply);
    outcome.first_try = 'report' in answer;
    if ('error' in answer) outcome.first_error = answer.error;
    while ('error' in answer && outcome.repairs < MAX_REPAIRS) {
      outcome.repairs++;
      onStep(`Korrektur ${outcome.repairs} …`);
      reply = await repair(answer.error);
      answer = await check(reply);
    }
    if ('error' in answer) return outcome;
    outcome.status = 'works';
    Object.assign(outcome, { effect: reply.effect, report: answer.report, comment: reply.comment });
    outcome.findings_before = answer.report.findings;
    if (!review) return outcome;

    onStep('Claude sieht sich das Ergebnis an …');
    const improved = await review(answer.report.stills, answer.report.findings);
    outcome.review = 'kept';
    if (!improved.effect) return outcome;
    const second = await check(improved);
    if ('report' in second && second.report.findings.length <= answer.report.findings.length) {
      outcome.review = 'changed';
      Object.assign(outcome, { effect: improved.effect, report: second.report, comment: improved.comment });
    } else {
      outcome.review = 'change_broke';
    }
  } catch (error) {
    if (!(error instanceof NoAnswer)) throw error;
    if (outcome.report) outcome.review = 'failed';
    else outcome.first_error ||= error.message;
  }
  return outcome;
}

// One probe at a time, otherwise the frame times would measure the other probes too.
let probeQueue: Promise<unknown> = Promise.resolve();
export function probe(request: ProbeRequest): Promise<ProbeAnswer> {
  const result = probeQueue.then(() => runProbe(request));
  probeQueue = result;
  return result;
}

function runProbe(request: ProbeRequest): Promise<ProbeAnswer> {
  return new Promise((resolve) => {
    const worker = new Worker(new URL('./probe.ts', import.meta.url), { type: 'module' });
    const finish = (answer: ProbeAnswer) => {
      clearTimeout(timer);
      worker.terminate();
      resolve(answer);
    };
    const timer = setTimeout(
      () => finish({ error: 'The shader is far too slow: the test did not finish within a minute.' }),
      PROBE_TIMEOUT_MS,
    );
    worker.onmessage = ({ data }: MessageEvent<ProbeAnswer>) => finish(data);
    worker.onerror = (event) => finish({ error: event.message || 'The test worker could not start.' });
    worker.postMessage(request);
  });
}

/** Drawn here so that no picture of the user's is sent to the model. */
export function testCover(): Promise<ImageBitmap> {
  const canvas = new OffscreenCanvas(1000, 1000);
  const context = canvas.getContext('2d')!;
  const sky = context.createLinearGradient(0, 0, 0, 1000);
  sky.addColorStop(0, '#20304f');
  sky.addColorStop(0.6, '#c9785c');
  sky.addColorStop(1, '#2b2233');
  context.fillStyle = sky;
  context.fillRect(0, 0, 1000, 1000);
  context.fillStyle = '#f3d9a4';
  context.beginPath();
  context.arc(500, 480, 130, 0, Math.PI * 2);
  context.fill();
  context.fillStyle = '#171320';
  context.beginPath();
  context.moveTo(0, 760);
  for (const [x, y] of [[220, 560], [400, 700], [640, 520], [1000, 740], [1000, 1000], [0, 1000]]) context.lineTo(x, y);
  context.fill();
  return createImageBitmap(canvas, { imageOrientation: 'flipY' });
}

