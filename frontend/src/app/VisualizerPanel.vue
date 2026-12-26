<script setup lang="ts">
import { computed } from 'vue';
import { CheckField, ColorField, SelectField, SliderField } from './fields';
import { useOpenProject } from './useProject';

const { visualizer: look } = useOpenProject().project;
const bars = computed(() => look.style === 'bars' || look.style === 'mirror');
</script>

<template>
  <div class="stack">
    <CheckField v-model="look.enabled" label="Visualizer einblenden" hint="Zeigt Frequenzen oder Wellenform über dem Effekt." />
    <SelectField v-model="look.style" label="Darstellung"
      :options="[['bars', 'Balken'], ['mirror', 'Balken, gespiegelt'], ['line', 'Wellenlinie'], ['area', 'Wellenfläche']]" />
    <div class="pair">
      <ColorField v-model="look.color" label="Farbe links" />
      <ColorField v-model="look.color_end" label="Farbe rechts" />
    </div>
    <SliderField v-model="look.opacity" label="Deckkraft" percent :min="0" :max="1" />
    <SliderField v-model="look.gain" label="Ausschlag" :min="0.1" :max="5" :step="0.1" />
    <SliderField v-if="look.style !== 'area'" v-model="look.thickness" :label="bars ? 'Balkenbreite' : 'Linienstärke'" percent :min="0.05" :max="1" />
    <div class="pair">
      <SliderField v-model="look.width" label="Breite" percent :min="0.05" :max="1" />
      <SliderField v-model="look.height" label="Höhe" percent :min="0.02" :max="1" />
    </div>
    <div class="pair">
      <SliderField v-model="look.x" label="Mitte waagerecht" percent :min="0" :max="1" />
      <SliderField v-model="look.y" label="Mitte senkrecht" percent :min="0" :max="1" />
    </div>
  </div>
</template>
