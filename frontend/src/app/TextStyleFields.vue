<script setup lang="ts">
import type { TextStyle } from '../project';
import { CheckField, ColorField, FieldGroup, SelectField, SliderField } from './fields';
import MediaField from './MediaField.vue';

const style = defineModel<TextStyle>({ required: true });
</script>

<template>
  <div class="pair">
    <SliderField v-model="style.size" label="Size" unit="%" :min="1" :max="25" :step="0.5" />
    <ColorField v-model="style.color" label="Color" />
  </div>
  <div class="pair">
    <SliderField v-model="style.x" label="Horizontal" percent :min="0" :max="1" />
    <SliderField v-model="style.y" label="Vertical" percent :min="0" :max="1" />
  </div>
  <SelectField v-model="style.align" label="Alignment" :options="[['left', 'Left'], ['center', 'Center'], ['right', 'Right']]" />
  <MediaField v-model="style.font" kind="font" label="Font file" empty="Default font" />
  <CheckField v-model="style.bold" label="Bold" />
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
