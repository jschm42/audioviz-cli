<script setup lang="ts">
import { SelectField, TextField } from './fields';
import { useOpenProject } from './useProject';

/** Copyright, license and AI note that every exported video carries. */
const AI_NOTES = [
  ['none', 'No note'],
  ['edited', 'Created with the help of AI'],
  ['created', 'Created by AI'],
] as const;
const LICENSES = [
  'All rights reserved',
  'CC BY 4.0, https://creativecommons.org/licenses/by/4.0/',
  'CC BY-SA 4.0, https://creativecommons.org/licenses/by-sa/4.0/',
  'CC BY-ND 4.0, https://creativecommons.org/licenses/by-nd/4.0/',
  'CC BY-NC 4.0, https://creativecommons.org/licenses/by-nc/4.0/',
  'CC BY-NC-SA 4.0, https://creativecommons.org/licenses/by-nc-sa/4.0/',
  'CC BY-NC-ND 4.0, https://creativecommons.org/licenses/by-nc-nd/4.0/',
  'CC0 1.0, https://creativecommons.org/publicdomain/zero/1.0/',
];

const { project } = useOpenProject();
const year = new Date().getFullYear();
</script>

<template>
  <div class="stack">
    <p class="note">These details are saved inside every video and Short that you export from now on. They are not visible in the picture.</p>
    <TextField v-model="project.rights.copyright" label="Copyright" :placeholder="`© ${year} Your name`" :maxlength="300" />
    <TextField v-model="project.rights.license" label="License" list="license-names" :maxlength="300" hint="Choose a suggestion or type your own terms." />
    <datalist id="license-names"><option v-for="license in LICENSES" :key="license" :value="license" /></datalist>
    <SelectField v-model="project.rights.ai" label="AI note" :options="AI_NOTES" hint="Think of the song, the lyrics, the pictures and the effect." />
    <p v-if="project.rights.ai !== 'none'" class="note">The EU AI Act has transparency rules for content made by AI. Platforms may remove the note when they process your video, so also switch on their own setting for AI content. If people have to see the note, add it in the section Text or in the description of the video.</p>
  </div>
</template>
