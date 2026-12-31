<script setup lang="ts">
import { computed } from 'vue';
import { CheckField, ColorField, FieldGroup, SelectField, SliderField } from './fields';
import { useOpenProject } from './useProject';
import { VISUALIZER_PRESETS } from './visualizerPresets';

// The server only takes whole numbers of bars and blocks, so typed ones are rounded.
const { visualizer: look } = useOpenProject().project;
const bars = computed(() => ['bars', 'mirror', 'dots'].includes(look.style));
const boxes = computed(() => look.style === 'bars' || look.style === 'mirror');
const spectrum = computed(() => look.style !== 'line' && look.style !== 'area');
const lines = computed(() => look.style === 'line' || look.style === 'curve');
const ring = computed(() => look.shape === 'ring');
const colorNames = computed(() => {
  if (look.gradient === 'up') return ['Inner color', 'Outer color'];
  if (look.gradient === 'loudness') return ['Quiet color', 'Loud color'];
  return ring.value ? ['First color', 'Last color'] : ['Left color', 'Right color'];
});
const middle = computed({
  get: () => look.color_mid !== null,
  set: (on) => { look.color_mid = on ? look.color : null; },
});
</script>

<template>
  <div class="stack">
    <CheckField v-model="look.enabled" label="Show visualizer" hint="Shows frequencies or the waveform above the effect." />
    <div role="group" aria-labelledby="visualizer-presets" class="grid gap-1.5">
      <span id="visualizer-presets" class="font-semibold">Start from a preset</span>
      <div class="actions">
        <button v-for="[name, form] in VISUALIZER_PRESETS" :key="name" @click="Object.assign(look, form, { enabled: true })">{{ name }}</button>
      </div>
      <small>Replaces all settings below except colors and opacity.</small>
    </div>
    <div class="pair">
      <SelectField v-model="look.style" label="Style"
        :options="[['bars', 'Bars'], ['mirror', 'Bars, mirrored'], ['dots', 'Dots'], ['curve', 'Spectrum line'], ['hills', 'Spectrum area'], ['line', 'Wave line'], ['area', 'Wave area']]" />
      <SelectField v-model="look.shape" label="Shape" :options="[['flat', 'Straight'], ['ring', 'Ring']]" />
    </div>
    <SliderField v-model="look.opacity" label="Opacity" percent :min="0" :max="1" />
    <SliderField v-model="look.gain" label="Amplitude" :min="0.1" :max="5" :step="0.1" />
    <SliderField v-if="bars || lines" v-model="look.thickness" :label="look.style === 'dots' ? 'Dot size' : bars ? 'Bar width' : 'Line width'" percent :min="0.05" :max="1" />

    <FieldGroup title="Colors">
      <SelectField v-model="look.gradient" label="Color changes" :options="[['across', ring ? 'Around the ring' : 'From left to right'], ['up', 'With the height'], ['loudness', 'With the loudness']]" />
      <div class="pair">
        <ColorField v-model="look.color" :label="colorNames[0]" />
        <ColorField v-model="look.color_end" :label="colorNames[1]" />
      </div>
      <CheckField v-model="middle" label="Third color in the middle" />
      <ColorField v-if="look.color_mid !== null" v-model="look.color_mid" label="Middle color" />
      <SliderField v-model="look.glow" label="Glow" percent :min="0" :max="1" />
    </FieldGroup>

    <FieldGroup title="Size and position">
      <div class="pair">
        <SliderField v-if="ring" v-model="look.radius" label="Radius" percent :min="0.02" :max="0.6" />
        <SliderField v-else v-model="look.width" label="Width" percent :min="0.05" :max="1" />
        <SliderField v-model="look.height" label="Height" percent :min="0.02" :max="1" />
      </div>
      <div class="pair">
        <SliderField v-model="look.x" label="Center X" percent :min="0" :max="1" />
        <SliderField v-model="look.y" label="Center Y" percent :min="0" :max="1" />
      </div>
      <SliderField v-model="look.rotation" label="Rotation" unit="°" :min="-180" :max="180" :step="1" />
    </FieldGroup>

    <FieldGroup v-if="spectrum" title="Frequencies">
      <SliderField :model-value="look.bars" @update:model-value="look.bars = Math.round($event)" :label="bars ? 'Number' : 'Points'" :min="4" :max="128" :step="1" />
      <SelectField v-model="look.order" label="Order" :options="[['rising', 'Low to high'], ['falling', 'High to low'], ['center', 'Low in the middle'], ['edges', 'Low at both ends']]" />
      <div class="pair">
        <SliderField v-model="look.low" label="From" unit="Hz" :min="40" :max="1000" :step="10" />
        <SliderField v-model="look.high" label="To" unit="Hz" :min="1500" :max="16000" :step="100" />
      </div>
      <SliderField v-model="look.contrast" label="Contrast" :min="0.3" :max="4" :step="0.1" hint="Higher values make quiet frequencies smaller." />
    </FieldGroup>

    <FieldGroup v-if="boxes" title="Bars">
      <SliderField v-model="look.roundness" label="Round corners" percent :min="0" :max="1" />
      <SliderField :model-value="look.segments" @update:model-value="look.segments = Math.round($event)" label="Blocks per bar" :min="0" :max="40" :step="1" hint="0 draws solid bars." />
    </FieldGroup>

    <FieldGroup title="Movement">
      <SliderField v-if="spectrum" v-model="look.fall" label="Fall time" unit="s" :min="0" :max="2" :step="0.05" hint="Higher values move more calmly." />
      <SliderField v-if="bars" v-model="look.peak_hold" label="Hold peak markers" unit="s" :min="0" :max="2" :step="0.1" hint="0 shows no markers." />
      <SliderField v-model="look.pulse" label="Grow with the bass" percent :min="0" :max="1" />
      <SliderField v-if="ring" v-model="look.spin" label="Turn per second" unit="°" :min="-90" :max="90" :step="1" />
    </FieldGroup>
  </div>
</template>
