<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue';
import { api } from '../api';
import { FieldGroup, ProblemText, SelectField } from './fields';
import { messageOf, useAction } from './useAction';
import { useOpenProject } from './useProject';

/** Lets the server listen to the song and put a time in front of every line. */
defineProps<{ disabled: boolean }>();
const text = defineModel<string>('text', { required: true });
const running = defineModel<boolean>('running', { required: true });

interface Models {
  installed: boolean;
  message: string;
  models: { id: string; megabytes: number; stored: boolean }[];
}

interface Job {
  state: 'none' | 'waiting' | 'downloading' | 'loading' | 'listening' | 'done' | 'failed';
  progress: number;
  message: string;
  model: string;
  /** The lyrics the job was started with. */
  source: string;
  result: { text: string; lines: number; guessed: string[] } | null;
}

const POLL_MS = 700;
const DEFAULT_MODEL = 'small';
const ABOUT: Record<string, string> = {
  tiny: 'fastest, misses a lot',
  base: 'fast, misses some',
  small: 'recommended',
  medium: 'more accurate, much slower',
  'large-v3-turbo': 'very accurate, slow',
  'large-v3': 'most accurate, very slow',
};
const LANGUAGES = [
  ['', 'Detect automatically'], ['en', 'English'], ['de', 'German'], ['fr', 'French'], ['es', 'Spanish'],
  ['it', 'Italian'], ['pt', 'Portuguese'], ['nl', 'Dutch'], ['pl', 'Polish'], ['tr', 'Turkish'],
  ['la', 'Latin'], ['ja', 'Japanese'], ['ko', 'Korean'],
] as const;
const RUNNING: Job['state'][] = ['waiting', 'downloading', 'loading', 'listening'];

const { id, flush } = useOpenProject();
const url = `/api/projects/${id}/align`;
const available = shallowRef<Models | null>(null);
const model = ref(DEFAULT_MODEL);
const language = ref<(typeof LANGUAGES)[number][0]>('');
const job = shallowRef<Job | null>(null);
const finished = shallowRef<{ before: string; after: string; lines: number; guessed: string[] } | null>(null);
const lost = ref('');
const { busy, problem, run } = useAction();
let timer: ReturnType<typeof setTimeout> | undefined;
let closed = false;

const size = (megabytes: number) =>
  (megabytes < 1000 ? `${megabytes} MB` : `${(megabytes / 1000).toLocaleString('en', { maximumFractionDigits: 1 })} GB`);
const step = computed(() => ({
  none: '', done: '', failed: '',
  waiting: 'Waiting for another recognition …',
  downloading: 'Downloading the model, only this once. This can take a few minutes …',
  loading: 'Loading the model …',
  listening: `Listening … ${Math.round((job.value?.progress ?? 0) * 100)}%`,
})[job.value?.state ?? 'none']);
const modelOptions = computed(() => available.value?.models.map((entry) => [entry.id, `${entry.id}, ${ABOUT[entry.id]}`] as const) ?? []);
const modelHint = computed(() => {
  const chosen = available.value?.models.find((entry) => entry.id === model.value);
  return chosen && !chosen.stored
    ? `Downloaded from Hugging Face the first time, about ${size(chosen.megabytes)}.`
    : 'Already on this computer, works without internet.';
});
const summary = computed(() => {
  if (!finished.value) return '';
  const { lines, guessed } = finished.value;
  return guessed.length
    ? `Heard ${lines - guessed.length} of ${lines} lines. These are only estimated, check them while the song plays:`
    : `All ${lines} lines have a time. Play the song and check them.`;
});

const loadModels = async () => { available.value = await api.get<Models>('/api/lyrics/models').catch(() => available.value); };
const poll = async () => {
  try {
    const answer = await api.get<Job>(url);
    if (closed) return;
    lost.value = '';
    job.value = answer;
  } catch (error) {
    if (closed) return;
    lost.value = messageOf(error);
    if (job.value) job.value = { ...job.value }; // tries again
  }
};
const take = ({ result, source }: Job) => {
  // The lyrics may have been edited in another tab meanwhile.
  if (result && text.value === source) {
    text.value = result.text;
    finished.value = { before: source, after: result.text, lines: result.lines, guessed: result.guessed };
  }
  job.value = null;
  api.remove(url).catch(() => undefined);
  loadModels();
};
watch(job, (current) => {
  clearTimeout(timer);
  const isRunning = !!current && RUNNING.includes(current.state);
  running.value = isRunning; // a model only shows its new value after the parent has rendered
  if (isRunning) timer = setTimeout(poll, POLL_MS);
  if (current?.state === 'done') take(current);
});
onMounted(() => {
  loadModels();
  poll(); // also finds a job that was started before another section was opened
});
onBeforeUnmount(() => {
  closed = true;
  clearTimeout(timer);
  running.value = false;
});

const start = () => run(async () => {
  finished.value = null;
  await flush(); // the server reads song and offset from the saved project
  const started = await api.post<Job>(url, { text: text.value, model: model.value, language: language.value || null });
  if (!closed) job.value = started;
});
const cancel = () => run(async () => {
  await api.remove(url);
  job.value = null;
});
const restore = () => {
  text.value = finished.value!.before;
  finished.value = null;
};
</script>

<template>
  <FieldGroup v-if="available && !available.installed" title="Find times automatically"><p class="note">{{ available.message }}</p></FieldGroup>
  <div v-else-if="running" class="grid justify-items-start gap-2 tabular-nums">
    <span role="status">{{ step }}</span>
    <progress :value="job?.state === 'listening' ? job.progress : undefined" aria-label="Recognition progress" />
    <button :disabled="busy" @click="cancel">Cancel</button>
    <ProblemText :text="lost || problem" />
  </div>
  <FieldGroup v-else title="Find times automatically" open>
    <p class="note">Speech recognition listens to the song and puts a time in front of every line. It runs on this computer, the song is not sent anywhere.</p>
    <SelectField v-if="available" v-model="model" label="Model" :options="modelOptions" :hint="modelHint" />
    <SelectField v-model="language" label="Language" :options="LANGUAGES" />
    <button class="btn-primary" :disabled="busy || disabled || !available || !text.trim()" @click="start">Find times</button>
    <ProblemText :text="problem || (job?.state === 'failed' ? job.message : '')" />
    <div v-if="finished" class="stack" role="status">
      <p>{{ summary }}</p>
      <ul v-if="finished.guessed.length" class="list-disc pl-[18px] text-quiet"><li v-for="(line, i) in finished.guessed" :key="i">{{ line }}</li></ul>
      <button v-if="text === finished.after && finished.before !== finished.after" @click="restore">Restore previous text</button>
    </div>
  </FieldGroup>
</template>
