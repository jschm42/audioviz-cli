<script setup lang="ts">
import { computed } from 'vue';
import { CheckField, ColorField, SelectField, SliderField } from './fields';
import { useOpenProject } from './useProject';

const { visualizer: look } = useOpenProject().project;
const bars = computed(() => look.style === 'bars' || look.style === 'mirror');
</script>

<template>
  <div class="stack">
    <CheckField v-model="look.enabled" label="Show visualizer" hint="Shows frequencies or the waveform above the effect." />
    <SelectField v-model="look.style" label="Style"
      :options="[['bars', 'Bars'], ['mirror', 'Bars, mirrored'], ['line', 'Wave line'], ['area', 'Wave area']]" />
    <div class="pair">
      <ColorField v-model="look.color" label="Left color" />
      <ColorField v-model="look.color_end" label="Right color" />
    </div>
    <SliderField v-model="look.opacity" label="Opacity" percent :min="0" :max="1" />
    <SliderField v-model="look.gain" label="Amplitude" :min="0.1" :max="5" :step="0.1" />
    <SliderField v-if="look.style !== 'area'" v-model="look.thickness" :label="bars ? 'Bar width' : 'Line width'" percent :min="0.05" :max="1" />
    <div class="pair">
      <SliderField v-model="look.width" label="Width" percent :min="0.05" :max="1" />
      <SliderField v-model="look.height" label="Height" percent :min="0.02" :max="1" />
    </div>
    <div class="pair">
      <SliderField v-model="look.x" label="Center X" percent :min="0" :max="1" />
      <SliderField v-model="look.y" label="Center Y" percent :min="0" :max="1" />
    </div>
  </div>
</template>
