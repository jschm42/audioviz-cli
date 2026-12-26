<script setup lang="ts">
import type { TextStyle } from '../project';
import { CheckField, ColorField, FieldGroup, SelectField, SliderField } from './fields';
import MediaField from './MediaField.vue';

const style = defineModel<TextStyle>({ required: true });
</script>

<template>
  <div class="pair">
    <SliderField v-model="style.size" label="Größe" unit="%" :min="1" :max="25" :step="0.5" />
    <ColorField v-model="style.color" label="Farbe" />
  </div>
  <div class="pair">
    <SliderField v-model="style.x" label="Waagerecht" percent :min="0" :max="1" />
    <SliderField v-model="style.y" label="Senkrecht" percent :min="0" :max="1" />
  </div>
  <SelectField v-model="style.align" label="Ausrichtung" :options="[['left', 'Linksbündig'], ['center', 'Zentriert'], ['right', 'Rechtsbündig']]" />
  <MediaField v-model="style.font" kind="font" label="Schriftdatei" empty="Standardschrift" />
  <CheckField v-model="style.bold" label="Fett" />
  <FieldGroup title="Schatten">
    <SliderField v-model="style.shadow_opacity" label="Deckkraft" percent :min="0" :max="1" />
    <ColorField v-model="style.shadow_color" label="Farbe" />
    <SliderField v-model="style.shadow_blur" label="Weichheit" unit="%" :min="0" :max="200" />
    <div class="pair">
      <SliderField v-model="style.shadow_x" label="Versatz waagerecht" unit="%" :min="-50" :max="50" />
      <SliderField v-model="style.shadow_y" label="Versatz senkrecht" unit="%" :min="-50" :max="50" />
    </div>
  </FieldGroup>
  <FieldGroup title="Rand">
    <SliderField v-model="style.border_width" label="Breite" unit="%" :min="0" :max="30" :step="0.5" />
    <ColorField v-model="style.border_color" label="Farbe" />
  </FieldGroup>
  <FieldGroup title="Kasten hinter dem Text">
    <CheckField v-model="style.box" label="Kasten zeigen" />
    <ColorField v-model="style.box_color" label="Farbe" />
    <SliderField v-model="style.box_opacity" label="Deckkraft" percent :min="0" :max="1" />
    <SliderField v-model="style.box_padding" label="Innenabstand" unit="%" :min="0" :max="200" />
  </FieldGroup>
</template>
