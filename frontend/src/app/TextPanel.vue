<script setup lang="ts">
import { computed } from 'vue';
import { FieldRow, NumberField } from './fields';
import ItemList from './ItemList.vue';
import LayerFields from './LayerFields.vue';
import TextStyleFields from './TextStyleFields.vue';
import { useItems } from './useItems';
import { plain, useOpenProject } from './useProject';

const MAX_TEXTS = 50;
const NEW_TEXT = { content: 'New text', seconds: 8 };
/** Distance of a new text to the one it was copied from, as a share of the height. */
const NEW_DISTANCE = 0.12;

const emit = defineEmits<{ seek: [seconds: number] }>();
const { project } = useOpenProject();
const { text } = project;
const { selected, item, starts, add, remove, move } = useItems(text);

const sequence = computed(() => text.mode === 'sequence');
const names = computed(() => text.items.map(({ content }) => content.trim().split('\n')[0] || 'Empty'));

const addText = () => {
  const last = text.items.at(-1);
  // The project always has the style of the lyrics, even if all texts were removed.
  const style = plain(last?.style ?? project.lyrics.style);
  // Texts that are visible together must not cover each other.
  if (last && !sequence.value) style.y += style.y > 0.5 ? -NEW_DISTANCE : NEW_DISTANCE;
  add({ ...NEW_TEXT, style });
};
</script>

<template>
  <div class="stack">
    <LayerFields v-model="project.text" noun="text" />
    <ItemList v-model="selected" label="Texts" :names="names" :starts="sequence ? starts : null" @move="move" @remove="remove" />
    <div class="actions">
      <button :disabled="text.items.length >= MAX_TEXTS" @click="addText">Add text</button>
      <button v-if="sequence && item" title="Jumps to the middle of the chosen text" @click="emit('seek', starts[selected] + item.seconds / 2)">Show in the preview</button>
    </div>
    <template v-if="item">
      <FieldRow v-slot="{ id }" label="Text" hint="{title} stands for the project title.">
        <textarea :id="id" v-model="item.content" rows="2" maxlength="2000" />
      </FieldRow>
      <NumberField v-if="sequence" :key="selected" v-model="item.seconds" label="Seconds" :min="0.2" :max="3600" :step="0.1" />
      <TextStyleFields v-model="item.style" />
    </template>
  </div>
</template>
