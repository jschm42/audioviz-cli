<script setup lang="ts">
import { onMounted, ref, shallowRef, useTemplateRef } from 'vue';
import { api } from '../api';
import { ProblemText, TextField } from './fields';
import { PROFILES_URL, type ProjectProfile } from './projectProfiles';
import { useAction } from './useAction';

/** Saves the settings of the project for new projects. */
const { projectId, flush } = defineProps<{ projectId: string; flush: () => Promise<void> }>();
const emit = defineEmits<{ close: [] }>();

const dialog = useTemplateRef<HTMLDialogElement>('dialog');
const profiles = shallowRef<ProjectProfile[]>([]);
const name = ref('');
const saved = ref('');
const { busy, problem, run } = useAction();
onMounted(() => {
  dialog.value?.showModal();
  run(async () => { profiles.value = await api.get(PROFILES_URL); });
});

const save = () => {
  const label = name.value.trim();
  const same = profiles.value.find((profile) => profile.name.toLowerCase() === label.toLowerCase());
  if (same && !confirm(`Replace the profile “${same.name}” with the settings of this project?`)) return;
  run(async () => {
    await flush(); // the server reads the saved project
    saved.value = (await api.post<ProjectProfile>(PROFILES_URL, { name: label, project: projectId })).name;
  });
};
</script>

<template>
  <dialog ref="dialog" class="m-auto max-h-[85vh] w-[min(480px,calc(100vw-2rem))] overflow-y-auto rounded-sm border border-line bg-panel p-6 text-text backdrop:bg-black/60"
    aria-labelledby="profile-title" @close="emit('close')">
    <form class="stack" @submit.prevent="save">
      <h2 id="profile-title">Save as profile</h2>
      <template v-if="saved">
        <p role="status">Saved as “{{ saved }}”. You can choose it when you create a project.</p>
        <button type="button" class="btn-primary" @click="dialog?.close()">Close</button>
      </template>
      <template v-else>
        <p>New projects can start with everything you set here, including background, images, fonts, copyright and the AI note. The song, the text of the lyrics, the file name of the export, the Shorts and the title, description and tags for platforms are left out.</p>
        <TextField v-model="name" label="Profile name" list="profile-names" :maxlength="60" hint="Choose an existing name to replace that profile." />
        <datalist id="profile-names"><option v-for="profile in profiles" :key="profile.id" :value="profile.name" /></datalist>
        <ProblemText :text="problem" />
        <div class="actions">
          <button class="btn-primary" :disabled="busy || !name.trim()">Save profile</button>
          <button type="button" @click="dialog?.close()">Cancel</button>
        </div>
      </template>
    </form>
  </dialog>
</template>
