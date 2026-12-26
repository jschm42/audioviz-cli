<script setup lang="ts">
import { computed, onMounted, ref, shallowRef, useId } from 'vue';
import { api } from '../api';
import { dollars } from './ai';
import { CheckField, NumberField, ProblemText, TextField } from './fields';
import type { Setup } from './providers';
import { messageOf, useAction } from './useAction';

interface Model {
  id: string;
  input_price?: number;
  output_price?: number;
  images?: boolean;
}

const { start, modelsUrl, save } = defineProps<{
  start: Setup;
  modelsUrl?: string;
  onlyModel?: boolean;
  button: string;
  /** A function instead of an event, because its errors are shown here. */
  save: (setup: Setup) => Promise<void>;
}>();
const emit = defineEmits<{ cancel: [] }>();

const KNOWN: [string, string][] = [
  ['OpenAI', 'https://api.openai.com/v1'],
  ['Ollama on this computer', 'http://localhost:11434/v1'],
  ['LM Studio on this computer', 'http://localhost:1234/v1'],
];

const setup = ref({ ...start });
const models = shallowRef<Model[]>([]);
const note = ref('');
const { busy, problem, run } = useAction();
const list = useId();
onMounted(async () => {
  if (!modelsUrl) return;
  try {
    models.value = await api.get(modelsUrl);
  } catch (error) {
    note.value = messageOf(error);
  }
});

const nameServer = (address: string) => {
  const preset = KNOWN.find(([, known]) => known === address);
  if (preset && !setup.value.name) setup.value.name = preset[0].split(' on ')[0];
};
const modelHint = computed(() => {
  const known = models.value.find((model) => model.id === setup.value.model);
  if (known?.input_price !== undefined) {
    const sight = known.images ? 'Can see pictures.' : 'Cannot see pictures, so it does not check its result.';
    return `${dollars(known.input_price)} per million input tokens, ${dollars(known.output_price!)} per million output tokens. ${sight}`;
  }
  return models.value.length ? `${models.value.length} models to choose from, type to search.` : note.value;
});
</script>

<template>
  <form class="stack" @submit.prevent="run(() => save({ ...setup }))">
    <template v-if="!onlyModel">
      <TextField v-model="setup.base_url" label="Address" placeholder="https://…/v1" :list="`${list}-urls`"
        :hint="start.base_url ? 'Changing to another server deletes the stored key.' : undefined" @update:model-value="nameServer" />
      <datalist :id="`${list}-urls`"><option v-for="[name, address] in KNOWN" :key="address" :value="address">{{ name }}</option></datalist>
      <TextField v-model="setup.name" label="Name" />
    </template>
    <TextField v-model="setup.model" label="Model" :list="list" :hint="modelHint" />
    <datalist :id="list"><option v-for="model in models" :key="model.id" :value="model.id" /></datalist>
    <template v-if="!onlyModel">
      <div class="pair">
        <NumberField v-model="setup.input_price" label="Input, $ per million tokens" :min="0" :max="10000" :step="0.01" />
        <NumberField v-model="setup.output_price" label="Output, $ per million tokens" :min="0" :max="10000" :step="0.01" />
      </div>
      <p class="note">The studio calculates the costs from these prices. With 0 the provider counts as free and the monthly limit does not apply.</p>
      <CheckField v-model="setup.images" label="The model can see pictures" hint="It then gets stills of its effect and makes improvements." />
    </template>
    <div class="actions">
      <button class="btn-primary" :disabled="busy">{{ button }}</button>
      <button type="button" @click="emit('cancel')">Cancel</button>
    </div>
    <ProblemText :text="problem" />
  </form>
</template>
