<script setup lang="ts">
import { FileButton, ProblemText } from './fields';
import { ACCEPT, copyShared, uploadFile } from './media';
import SharedFiles from './SharedFiles.vue';
import { useAction } from './useAction';
import { useOpenProject } from './useProject';

/** Choose a file from this computer or from the folder named in the settings. */
const { kind } = defineProps<{ kind: 'audio' | 'font'; label: string; empty: string }>();
const model = defineModel<string | null>({ required: true });

const { id } = useOpenProject();
const { busy, problem, run } = useAction();
const upload = ([file]: File[]) => run(async () => { model.value = await uploadFile(id, kind, file); });
const copy = (name: string) => run(async () => { model.value = await copyShared(id, kind, name); });
</script>

<template>
  <div class="grid gap-1.5">
    <span class="font-semibold">{{ label }}</span>
    <span class="wrap-anywhere text-quiet">{{ busy ? 'Copying …' : model ? model.replace('assets/', '') : empty }}</span>
    <div class="actions">
      <FileButton :label="model ? 'Other file' : 'Choose file'" :accept="ACCEPT[kind]" :disabled="busy" @files="upload" />
      <button v-if="model" :disabled="busy" @click="model = null">Remove</button>
    </div>
    <SharedFiles v-if="kind === 'font'" :kind="kind" :label="`Choose ${label.toLowerCase()} from the folder`" :disabled="busy" @choose="copy" />
    <ProblemText :text="problem" />
  </div>
</template>
