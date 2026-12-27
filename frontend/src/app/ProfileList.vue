<script setup lang="ts">
import { api } from '../api';
import { ProblemText } from './fields';
import { PROFILES_URL, type ProjectProfile } from './projectProfiles';
import { useAction } from './useAction';

defineProps<{ profiles: ProjectProfile[] }>();
const emit = defineEmits<{ change: [] }>();
const { busy, problem, run } = useAction();

const remove = (profile: ProjectProfile) => {
  if (!confirm(`Delete the profile “${profile.name}”? Projects that were created with it stay as they are.`)) return;
  run(async () => {
    await api.remove(`${PROFILES_URL}/${profile.id}`);
    emit('change');
  });
};
</script>

<template>
  <section class="grid max-w-[640px] gap-3 border-t border-line pt-6">
    <h2>Project profiles</h2>
    <p>A profile fills in the settings of a new project. To create or change one, open a project and choose “Save as profile”.</p>
    <ul v-if="profiles.length" class="grid gap-2">
      <li v-for="profile in profiles" :key="profile.id" class="flex items-center justify-between gap-4">
        <span class="min-w-0 wrap-anywhere">{{ profile.name }}</span>
        <button :disabled="busy" :aria-label="`Delete profile ${profile.name}`" @click="remove(profile)">Delete</button>
      </li>
    </ul>
    <ProblemText :text="problem" />
  </section>
</template>
