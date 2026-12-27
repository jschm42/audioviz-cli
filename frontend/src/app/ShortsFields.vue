<script setup lang="ts">
import { MAX_SHORT_SECONDS, MAX_SHORTS } from '../shorts';
import { CheckField, NumberField } from './fields';
import { useOpenProject } from './useProject';

/** Which parts of the song become portrait videos. */
const { position } = defineProps<{ position: () => number; disabled: boolean }>();
const preview = defineModel<boolean>('preview', { required: true });
const emit = defineEmits<{ export: [indexes: number[]]; seek: [seconds: number] }>();

const NEW_SECONDS = 30;
const { project } = useOpenProject();

const now = () => Math.round(position() * 10) / 10;
const add = () => project.export.shorts.push({ start: now(), seconds: NEW_SECONDS });
const all = () => emit('export', project.export.shorts.map((_, index) => index));
</script>

<template>
  <section class="stack border-t border-line pt-3.5" aria-labelledby="shorts-title">
    <h3 id="shorts-title" class="font-semibold">Shorts</h3>
    <p class="note">Parts of the song as portrait videos with 1080 × 1920 pixels. They are drawn anew, not cropped. The strongest 15 to 45 seconds of the song are a good choice.</p>
    <CheckField v-model="preview" label="Preview in portrait" hint="Shows whether texts and images fit." />
    <ol class="grid gap-3.5">
      <li v-for="(short, i) in project.export.shorts" :key="i">
        <fieldset class="stack min-w-0" :disabled="disabled">
          <legend class="mb-1.5 font-semibold">Short {{ i + 1 }}</legend>
          <div class="pair">
            <NumberField v-model="short.start" label="Start in seconds" :min="0" :max="36000" :step="0.1" />
            <NumberField v-model="short.seconds" label="Length in seconds" :min="1" :max="MAX_SHORT_SECONDS" :step="0.1" />
          </div>
          <div class="actions">
            <button title="Starts this Short where the timeline is now" @click="short.start = now()">Start here</button>
            <button title="Moves the timeline to the start of this Short" @click="emit('seek', short.start)">Go to start</button>
            <button @click="emit('export', [i])">Export</button>
            <button :aria-label="`Remove Short ${i + 1}`" @click="project.export.shorts.splice(i, 1)">Remove</button>
          </div>
        </fieldset>
      </li>
    </ol>
    <div class="actions">
      <button :disabled="disabled || project.export.shorts.length >= MAX_SHORTS" title="Starts where the timeline is now" @click="add">Add Short</button>
      <button v-if="project.export.shorts.length > 1" :disabled="disabled" @click="all">Export all Shorts</button>
    </div>
  </section>
</template>
