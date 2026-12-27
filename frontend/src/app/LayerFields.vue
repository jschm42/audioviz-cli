<script setup lang="ts" generic="T extends { seconds: number }">
import { computed } from 'vue';
import type { Layer } from '../project';
import { CheckField, SelectField, SliderField } from './fields';

/** When the texts or images of a layer are visible. */
const { noun } = defineProps<{ noun: 'text' | 'image' }>();
const layer = defineModel<Layer<T>>({ required: true });
const sequence = computed(() => layer.value.mode === 'sequence');
</script>

<template>
  <CheckField v-model="layer.enabled" :label="`Show ${noun}s`" />
  <SelectField v-model="layer.mode" :label="`Several ${noun}s`" :options="[['together', 'All at the same time'], ['sequence', 'One after the other']]"
    :hint="sequence ? undefined : `Every ${noun} has its own position.`" />
  <CheckField v-if="sequence" v-model="layer.repeat" label="Start over until the song ends" />
  <SliderField v-model="layer.fade" label="Fade in and out" unit="s" :min="0" :max="5" :step="0.1"
    :hint="sequence ? `0 is off. Applies to every ${noun}.` : `0 is off. The ${noun}s fade in at the start of the song and out at its end.`" />
</template>
