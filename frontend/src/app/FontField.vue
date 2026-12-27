<script setup lang="ts">
import { computed } from 'vue';
import { bundledFont, fontPath, FONTS } from '../fonts';
import { FieldRow } from './fields';
import MediaField from './MediaField.vue';

/** One of the included fonts or a file of the user. */
const model = defineModel<string | null>({ required: true });
/** The chosen font has no bold letters of its own and looks best without. */
const emit = defineEmits<{ thin: [] }>();

const own = computed({
  get: () => (model.value?.startsWith('assets/') ? model.value : null),
  set: (path) => { model.value = path; },
});
const choose = (event: Event) => {
  model.value = (event.target as HTMLSelectElement).value || null;
  const font = bundledFont(model.value);
  if (font && !font.weight) emit('thin');
};
</script>

<template>
  <FieldRow v-slot="{ id }" label="Font">
    <select :id="id" :value="model ?? ''" @change="choose">
      <option value="">Default font</option>
      <option v-if="own" :value="own">Your font file</option>
      <optgroup label="Included fonts">
        <option v-for="font in FONTS" :key="font.id" :value="fontPath(font)">{{ font.name }} ({{ font.music }})</option>
      </optgroup>
    </select>
  </FieldRow>
  <MediaField v-model="own" kind="font" label="Your font file" empty="None" />
</template>
