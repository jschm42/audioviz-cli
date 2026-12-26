<script setup lang="ts">
import { computed } from 'vue';
import { dollars } from './ai';
import { ProblemText } from './fields';
import type { Variant } from './useGenerator';

const { variant } = defineProps<{ variant: Variant; inUse: boolean }>();
const emit = defineEmits<{ use: [] }>();

const STILLS = ['Leise Stelle', 'Laute Stelle', 'Beat'];

const outcome = computed(() => variant.outcome);
const failure = computed(() => {
  if (!outcome.value) return '';
  return outcome.value.status === 'unusable'
    ? 'Der Shader läuft auch nach den Korrekturen nicht. Versuche es noch einmal oder beschreibe den Wunsch anders.'
    : outcome.value.first_error;
});
</script>

<template>
  <li class="grid gap-2 border-t border-line pt-3.5">
    <template v-if="outcome?.effect">
      <strong>{{ outcome.effect.name }}</strong>
      <div class="grid grid-cols-3 gap-[3px]">
        <img v-for="([caption, data], i) in outcome.report?.stills" :key="caption" class="w-full" :src="`data:image/jpeg;base64,${data}`" :alt="STILLS[i]" />
      </div>
      <p>{{ outcome.comment }}</p>
      <ProblemText v-for="finding in outcome.report?.findings" :key="finding" :text="finding" />
      <div class="actions">
        <button class="btn-primary" :disabled="inUse" @click="emit('use')">{{ inUse ? 'Im Projekt' : 'Übernehmen' }}</button>
        <small v-if="variant.cost > 0">{{ dollars(variant.cost) }}</small>
      </div>
    </template>
    <template v-else>
      <p v-if="variant.direction">{{ variant.direction }}</p>
      <ProblemText :text="variant.problem" />
      <ProblemText :text="failure" />
      <p v-if="!outcome && !variant.problem" class="text-accent" role="status">{{ variant.step }}</p>
      <small v-if="variant.cost > 0">{{ dollars(variant.cost) }}</small>
    </template>
  </li>
</template>
