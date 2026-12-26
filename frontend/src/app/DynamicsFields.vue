<script setup lang="ts">
import type { Dynamics } from '../project';
import { NumberField } from './fields';

// The server refuses a noise floor above the threshold, so each limits the other.
const dynamics = defineModel<Dynamics>({ required: true });
</script>

<template>
  <div class="pair">
    <NumberField v-model="dynamics.threshold" label="Schwelle in dB" :min="dynamics.noise_floor" :max="0" :step="0.5" />
    <NumberField v-model="dynamics.ratio" label="Verhältnis" :min="1" :max="20" :step="0.05" />
  </div>
  <NumberField v-model="dynamics.noise_floor" label="Rauschgrenze in dB" :min="-90" :max="dynamics.threshold" :step="0.5" />
  <div class="pair">
    <NumberField v-model="dynamics.attack" label="Ansprechen in ms" :min="0.1" :max="2000" :step="0.1" />
    <NumberField v-model="dynamics.release" label="Loslassen in ms" :min="1" :max="9000" />
  </div>
</template>
