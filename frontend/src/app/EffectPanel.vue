<script setup lang="ts">
import { computed, onMounted, ref, shallowRef } from 'vue';
import { AUDIO_SOURCES, type AudioSource } from '../analysis';
import { api } from '../api';
import { EFFECTS, SYNC_TEST, type Effect, type EffectParam } from '../effects';
import EffectCover from './EffectCover.vue';
import { ProblemText, SelectField, SliderField, TextField } from './fields';
import type { LibraryEntry } from './library';
import { useAction } from './useAction';
import { plain, useOpenProject } from './useProject';

const emit = defineEmits<{ create: [] }>();

const SOURCES: Record<AudioSource, string> = {
  level: 'Lautstärke', bass: 'Bässe', mid: 'Mitten', treble: 'Höhen', onset: 'Anschläge', beat: 'Beat',
};
const SOURCE_OPTIONS: [AudioSource | '', string][] = [['', 'Nichts'], ...AUDIO_SOURCES.map((key): [AudioSource, string] => [key, SOURCES[key]])];
const PICTURE = 'mb-[5px] flex aspect-video h-auto w-full bg-stage object-cover';

const { project } = useOpenProject();
const library = shallowRef<LibraryEntry[]>([]);
const savedName = ref('');
const { busy, problem, run } = useAction();
const load = async () => { library.value = await api.get('/api/effects'); };
onMounted(() => run(load));

const effect = computed(() => project.effect);
const choices = computed((): { effect: Effect; thumbnail?: string }[] => [
  ...library.value, ...[...EFFECTS, SYNC_TEST].map((builtIn) => ({ effect: builtIn })),
]);
const choose = (next: Effect | null) => { project.effect = plain(next); };
const follow = (param: EffectParam, source: AudioSource | '') => {
  if (source) param.mod = { source, amount: param.mod?.amount ?? (param.max - param.min) / 2 };
  else delete param.mod;
};
const save = () => run(async () => {
  const entry = await api.post<LibraryEntry>('/api/effects', { effect: project.effect });
  if (project.effect) project.effect.id = entry.effect.id;
  await load();
  savedName.value = entry.effect.name;
});
</script>

<template>
  <div class="stack">
    <div class="grid grid-cols-2 gap-2.5 [&>button]:flex [&>button]:flex-col [&>button]:items-center [&>button]:overflow-hidden [&>button]:bg-ground [&>button]:p-0 [&>button]:pb-1.5 [&>button]:text-[0.87rem] [&>button[aria-pressed=true]]:border-accent! [&>button[aria-pressed=true]]:ring-1 [&>button[aria-pressed=true]]:ring-accent">
      <button :aria-pressed="!effect" @click="choose(null)"><span :class="PICTURE" />Kein Effekt</button>
      <button v-for="choice in choices" :key="choice.effect.id" :aria-pressed="effect?.id === choice.effect.id" @click="choose(choice.effect)">
        <EffectCover v-bind="choice" :class="PICTURE" />{{ choice.effect.name }}
      </button>
    </div>
    <button @click="emit('create')">Neuen Effekt mit KI erzeugen</button>
    <ProblemText :text="problem" />
    <template v-if="effect">
      <SliderField v-model="project.effect_opacity" label="Deckkraft des Effekts" percent :min="0" :max="1" />
      <SelectField v-model="effect.blend" label="Mischung mit dem Bild" :options="[['normal', 'Überdecken'], ['screen', 'Aufhellen']]" />
      <div>
        <span class="font-semibold">Farben</span>
        <div class="grid grid-cols-5 gap-1.5">
          <input v-for="(_, i) in effect.palette" :key="i" v-model="effect.palette[i]" type="color" :aria-label="`Farbe ${i + 1}`" />
        </div>
      </div>
      <fieldset v-for="(param, key) in effect.params" :key="key" class="grid min-w-0 gap-2.5 border-t border-line pt-2.5">
        <legend class="float-left font-semibold">{{ param.label }}</legend>
        <SliderField v-model="param.value" label="Wert" :min="param.min" :max="param.max" />
        <div class="pair">
          <SelectField label="Folgt der Musik" :model-value="param.mod?.source ?? ''" :options="SOURCE_OPTIONS" @update:model-value="(source) => follow(param, source)" />
          <SliderField v-if="param.mod" v-model="param.mod.amount" label="Stärke" :min="param.min - param.max" :max="param.max - param.min" />
        </div>
      </fieldset>
      <TextField v-model="effect.name" label="Name des Effekts" hint="Mit diesem Namen lassen sich deine Einstellungen als eigener Effekt für andere Projekte sichern."
        @update:model-value="savedName = ''" />
      <button :disabled="busy || !effect.name.trim()" @click="save">Als eigenen Effekt sichern</button>
      <p v-if="savedName" class="note" role="status">„{{ savedName }}“ steht jetzt unter Effekte.</p>
    </template>
  </div>
</template>
