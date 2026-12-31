<script setup lang="ts">
import type { Shadow } from '../overlay';
import { ColorField, FieldGroup, SliderField } from './fields';

const shadow = defineModel<Shadow>({ required: true });
</script>

<template>
  <FieldGroup title="Shadow">
    <SliderField v-model="shadow.shadow_opacity" label="Opacity" percent :min="0" :max="1"
      :hint="shadow.shadow_opacity ? 'A dark shadow is hard to see on a dark background. Choose a light color there.' : 'The shadow is off. Raise the opacity to see it.'" />
    <template v-if="shadow.shadow_opacity > 0">
      <ColorField v-model="shadow.shadow_color" label="Color" />
      <SliderField v-model="shadow.shadow_blur" label="Softness" unit="%" :min="0" :max="200" />
      <div class="pair">
        <SliderField v-model="shadow.shadow_x" label="Horizontal offset" unit="%" :min="-50" :max="50" />
        <SliderField v-model="shadow.shadow_y" label="Vertical offset" unit="%" :min="-50" :max="50" />
      </div>
    </template>
  </FieldGroup>
</template>
