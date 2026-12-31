<script setup lang="ts">
import type { TextStyle } from '../project';
import { CheckField, ColorField, FieldGroup, SelectField, SliderField } from './fields';
import FontField from './FontField.vue';

const GRADIENTS = [['none', 'Off'], ['vertical', 'Top to bottom'], ['horizontal', 'Left to right']] as const;
const ANIMATIONS = [
  ['none', 'At once'], ['rise', 'Rise'], ['zoom', 'Zoom in'], ['words', 'Word by word'], ['letters', 'Letter by letter'],
] as const;

const style = defineModel<TextStyle>({ required: true });
</script>

<template>
  <div class="pair">
    <SliderField v-model="style.size" label="Size" unit="%" :min="1" :max="25" :step="0.5" />
    <ColorField v-model="style.color" label="Color" />
  </div>
  <SliderField v-model="style.opacity" label="Opacity" percent :min="0" :max="1" />
  <div class="pair">
    <SliderField v-model="style.x" label="Horizontal" percent :min="0" :max="1" />
    <SliderField v-model="style.y" label="Vertical" percent :min="0" :max="1" />
  </div>
  <SelectField v-model="style.align" label="Alignment" :options="[['left', 'Left'], ['center', 'Center'], ['right', 'Right']]" />
  <FontField v-model="style.font" @thin="style.bold = false" />
  <CheckField v-model="style.bold" label="Bold" />
  <FieldGroup title="Gradient">
    <SelectField v-model="style.gradient" label="Direction" :options="GRADIENTS" />
    <ColorField v-if="style.gradient !== 'none'" v-model="style.color_end" label="Second color" />
  </FieldGroup>
  <FieldGroup title="Animation">
    <SelectField v-model="style.animation" label="Text appears" :options="ANIMATIONS" />
    <SliderField v-if="style.animation !== 'none'" v-model="style.animation_seconds" label="Duration" unit="s" :min="0.1" :max="10" :step="0.1" />
  </FieldGroup>
  <FieldGroup title="Glow">
    <SliderField v-model="style.glow_opacity" label="Opacity" percent :min="0" :max="1" />
    <ColorField v-model="style.glow_color" label="Color" />
    <SliderField v-model="style.glow_size" label="Size" unit="%" :min="0" :max="200" />
  </FieldGroup>
  <FieldGroup title="Shadow">
    <SliderField v-model="style.shadow_opacity" label="Opacity" percent :min="0" :max="1" />
    <ColorField v-model="style.shadow_color" label="Color" />
    <SliderField v-model="style.shadow_blur" label="Softness" unit="%" :min="0" :max="200" />
    <div class="pair">
      <SliderField v-model="style.shadow_x" label="Horizontal offset" unit="%" :min="-50" :max="50" />
      <SliderField v-model="style.shadow_y" label="Vertical offset" unit="%" :min="-50" :max="50" />
    </div>
  </FieldGroup>
  <FieldGroup title="Outline">
    <SliderField v-model="style.border_width" label="Width" unit="%" :min="0" :max="30" :step="0.5" />
    <ColorField v-model="style.border_color" label="Color" />
  </FieldGroup>
  <FieldGroup title="Box behind the text">
    <CheckField v-model="style.box" label="Show box" />
    <ColorField v-model="style.box_color" label="Color" />
    <SliderField v-model="style.box_opacity" label="Opacity" percent :min="0" :max="1" />
    <SliderField v-model="style.box_padding" label="Padding" unit="%" :min="0" :max="200" />
  </FieldGroup>
</template>
