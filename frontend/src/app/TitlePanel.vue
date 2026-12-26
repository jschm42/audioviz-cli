<script setup lang="ts">
import { CheckField, FieldRow } from './fields';
import TextStyleFields from './TextStyleFields.vue';
import { useOpenProject } from './useProject';

const { text } = useOpenProject().project;
</script>

<template>
  <div class="stack">
    <CheckField v-model="text.enabled" label="Show text" />
    <FieldRow v-slot="{ id }" label="Text" hint="{title} stands for the project title.">
      <textarea :id="id" v-model="text.content" rows="2" maxlength="2000" />
    </FieldRow>
    <TextStyleFields v-model="text.style" />
  </div>
</template>
