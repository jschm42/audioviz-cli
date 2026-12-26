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
  ['Ollama auf diesem Rechner', 'http://localhost:11434/v1'],
  ['LM Studio auf diesem Rechner', 'http://localhost:1234/v1'],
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
  if (preset && !setup.value.name) setup.value.name = preset[0].split(' auf ')[0];
};
const modelHint = computed(() => {
  const known = models.value.find((model) => model.id === setup.value.model);
  if (known?.input_price !== undefined) {
    const sight = known.images ? 'Kann Bilder sehen.' : 'Kann keine Bilder sehen und prüft sein Ergebnis deshalb nicht.';
    return `${dollars(known.input_price)} je Million Token Eingabe, ${dollars(known.output_price!)} je Million Token Ausgabe. ${sight}`;
  }
  return models.value.length ? `${models.value.length} Modelle zur Auswahl, tippe zum Suchen.` : note.value;
});
</script>

<template>
  <form class="stack" @submit.prevent="run(() => save({ ...setup }))">
    <template v-if="!onlyModel">
      <TextField v-model="setup.base_url" label="Adresse" placeholder="https://…/v1" :list="`${list}-urls`"
        :hint="start.base_url ? 'Bei einem Wechsel zu einem anderen Server wird der gespeicherte Schlüssel gelöscht.' : undefined" @update:model-value="nameServer" />
      <datalist :id="`${list}-urls`"><option v-for="[name, address] in KNOWN" :key="address" :value="address">{{ name }}</option></datalist>
      <TextField v-model="setup.name" label="Name" />
    </template>
    <TextField v-model="setup.model" label="Modell" :list="list" :hint="modelHint" />
    <datalist :id="list"><option v-for="model in models" :key="model.id" :value="model.id" /></datalist>
    <template v-if="!onlyModel">
      <div class="pair">
        <NumberField v-model="setup.input_price" label="Eingabe, $ je Mio. Token" :min="0" :max="10000" :step="0.01" />
        <NumberField v-model="setup.output_price" label="Ausgabe, $ je Mio. Token" :min="0" :max="10000" :step="0.01" />
      </div>
      <p class="note">Aus diesen Preisen rechnet das Studio den Verbrauch. Bei 0 zählt der Anbieter als kostenlos und die Monatsgrenze greift nicht.</p>
      <CheckField v-model="setup.images" label="Das Modell kann Bilder sehen" hint="Dann bekommt es Standbilder seines Effekts und bessert nach." />
    </template>
    <div class="actions">
      <button class="btn-primary" :disabled="busy">{{ button }}</button>
      <button type="button" @click="emit('cancel')">Abbrechen</button>
    </div>
    <ProblemText :text="problem" />
  </form>
</template>
