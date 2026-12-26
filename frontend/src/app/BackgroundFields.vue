<script setup lang="ts">
import { computed } from 'vue';
import { fileUrl } from '../api';
import { isVideo, type Clip } from '../project';
import { CheckField, ColorField, FileButton, NumberField, ProblemText, SelectField, SliderField } from './fields';
import { ACCEPT, copyShared, uploadFile } from './media';
import SharedFiles from './SharedFiles.vue';
import { useAction } from './useAction';
import { useOpenProject } from './useProject';

const NEW_PICTURE_SECONDS = 8;
const NEW_EXCERPT_SECONDS = 10;
const SECONDS = { min: 0.2, max: 3600, step: 0.1 };

const { id, project } = useOpenProject();
const { background } = project;
const { busy, problem, run } = useAction();

const clips = computed(() => background.clips);
const pictures = computed(() => clips.value.filter((clip) => !isVideo(clip.src)));
const pictureSeconds = computed({
  get: () => pictures.value[0].duration ?? NEW_PICTURE_SECONDS,
  set: (seconds) => { for (const clip of pictures.value) clip.duration = seconds; },
});
const info = computed(() => {
  if (busy.value) return 'Wird übernommen …';
  if (!clips.value.length) return 'Noch keine Bilder oder Videos';
  return clips.value.length > 1 ? 'Läuft der Reihe nach und beginnt von vorn, bis der Song endet.' : '';
});

const nameOf = (clip: Clip) => clip.src.replace('assets/', '');
// A single picture is shown for the whole song, and a video in full length has no time to set.
const hasSeconds = (clip: Clip) => (isVideo(clip.src) ? clip.duration !== null : clips.value.length > 1);

const add = (path: string) => { background.clips.push({ src: path, duration: isVideo(path) ? null : NEW_PICTURE_SECONDS }); };
// One after the other, so that they end up in the order they were chosen in.
const upload = (files: File[]) => run(async () => { for (const file of files) add(await uploadFile(id, 'background', file)); });
const copy = (name: string) => run(async () => add(await copyShared(id, 'background', name)));
const move = (index: number, by: -1 | 1) => {
  const [clip] = background.clips.splice(index, 1);
  background.clips.splice(index + by, 0, clip);
};
</script>

<template>
  <section class="stack" aria-label="Hintergrund">
    <div class="grid gap-1.5">
      <span class="font-semibold">Hintergrund</span>
      <span class="wrap-anywhere text-quiet">{{ info }}</span>
      <div class="actions">
        <FileButton label="Bilder oder Videos hinzufügen" :accept="ACCEPT.background" multiple :disabled="busy" @files="upload" />
      </div>
      <SharedFiles kind="background" label="Hintergrund aus dem Ordner hinzufügen" :disabled="busy" @choose="copy" />
      <ProblemText :text="problem" />
    </div>
    <ol v-if="clips.length" class="grid gap-3.5">
      <li v-for="(clip, i) in clips" :key="`${i} ${clip.src}`" class="grid grid-cols-[104px_minmax(0,1fr)] items-start gap-3">
        <video v-if="isVideo(clip.src)" class="aspect-video w-full bg-stage object-cover" :src="fileUrl(id, clip.src)" muted preload="metadata" />
        <img v-else class="aspect-video w-full bg-stage object-cover" :src="fileUrl(id, clip.src)" alt="" loading="lazy" />
        <div class="grid gap-2">
          <span class="wrap-anywhere text-quiet">{{ nameOf(clip) }}</span>
          <CheckField v-if="isVideo(clip.src)" label="In voller Länge" :model-value="clip.duration === null"
            @update:model-value="(whole) => { clip.duration = whole ? null : NEW_EXCERPT_SECONDS; }" />
          <NumberField v-if="hasSeconds(clip)" label="Sekunden" v-bind="SECONDS" :model-value="clip.duration ?? NEW_PICTURE_SECONDS"
            @update:model-value="(seconds) => { clip.duration = seconds; }" />
          <div class="actions">
            <button :disabled="i === 0" :aria-label="`${nameOf(clip)} nach oben`" title="Nach oben" @click="move(i, -1)">↑</button>
            <button :disabled="i === clips.length - 1" :aria-label="`${nameOf(clip)} nach unten`" title="Nach unten" @click="move(i, 1)">↓</button>
            <button :aria-label="`${nameOf(clip)} entfernen`" @click="clips.splice(i, 1)">Entfernen</button>
          </div>
        </div>
      </li>
    </ol>
    <NumberField v-if="pictures.length > 1" v-model="pictureSeconds" label="Alle Bilder so viele Sekunden zeigen" v-bind="SECONDS" />
    <SliderField v-if="clips.length > 1 || clips.length > pictures.length" v-model="background.transition" label="Überblendung" unit="s" :min="0" :max="5" :step="0.1"
      hint="0 schneidet hart. Eine Überblendung dauert höchstens halb so lang wie der kürzeste Teil." />
    <template v-if="clips.length">
      <SelectField v-model="background.fit" label="Einpassen" :options="[['cover', 'Fläche füllen, Rand abschneiden'], ['contain', 'Ganz zeigen, Rand einfärben']]" />
      <SliderField v-model="background.brightness" label="Helligkeit" percent :min="0" :max="1" />
    </template>
    <ColorField v-model="background.color" label="Hintergrundfarbe" />
  </section>
</template>
