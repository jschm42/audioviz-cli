<script setup lang="ts">
import { computed } from 'vue';
import { fileUrl } from '../api';
import { FileButton, NumberField, ProblemText, SliderField } from './fields';
import ItemList from './ItemList.vue';
import LayerFields from './LayerFields.vue';
import { ACCEPT, copyShared, uploadFile } from './media';
import ShadowFields from './ShadowFields.vue';
import SharedFiles from './SharedFiles.vue';
import { useAction } from './useAction';
import { useItems } from './useItems';
import { useOpenProject } from './useProject';

const MAX_IMAGES = 50;
const NO_SHADOW = { shadow_color: '#000000', shadow_opacity: 0, shadow_blur: 15, shadow_x: 5, shadow_y: 5 };
const NEW_IMAGE = { seconds: 8, size: 30, y: 0.5, opacity: 1, rotation: 0, corners: 0, ...NO_SHADOW };
/** Images that are visible together start next to each other. */
const PLACES = [0.5, 0.2, 0.8];

const emit = defineEmits<{ seek: [seconds: number] }>();
const { id, project } = useOpenProject();
const { images } = project;
const { selected, item, starts, add, remove, move } = useItems(images);
const { busy, problem, run } = useAction();

const sequence = computed(() => images.mode === 'sequence');
const names = computed(() => images.items.map(({ src }) => src.replace('assets/', '')));
const full = computed(() => images.items.length >= MAX_IMAGES);

const addImage = (src: string) => add({ ...NEW_IMAGE, src, x: sequence.value ? 0.5 : PLACES[images.items.length % PLACES.length] });
// One after the other, so that they end up in the order they were chosen in.
const upload = (files: File[]) => run(async () => {
  for (const file of files.slice(0, MAX_IMAGES - images.items.length)) addImage(await uploadFile(id, 'image', file));
});
const copy = (name: string) => run(async () => addImage(await copyShared(id, 'image', name)));
</script>

<template>
  <div class="stack">
    <LayerFields v-model="project.images" noun="image" />
    <p v-if="!images.items.length" class="text-quiet">Images are in front of the effect and behind the lyrics and texts, for example a logo or a cover.</p>
    <ItemList v-model="selected" label="Images" :names="names" :starts="sequence ? starts : null" @move="move" @remove="remove">
      <template #picture="{ index }">
        <img class="size-8 shrink-0 bg-stage object-contain" :src="fileUrl(id, images.items[index].src)" alt="" loading="lazy" />
      </template>
    </ItemList>
    <div class="actions">
      <FileButton label="Add images" :accept="ACCEPT.image" multiple :disabled="busy || full" @files="upload" />
      <button v-if="sequence && item" title="Jumps to the middle of the chosen image" @click="emit('seek', starts[selected] + item.seconds / 2)">Show in the preview</button>
    </div>
    <SharedFiles kind="image" label="Add image from the folder" :disabled="busy || full" @choose="copy" />
    <ProblemText :text="problem" />
    <template v-if="item">
      <NumberField v-if="sequence" :key="selected" v-model="item.seconds" label="Seconds" :min="0.2" :max="3600" :step="0.1" />
      <div class="pair">
        <SliderField v-model="item.size" label="Size" unit="%" :min="1" :max="200" :step="1" />
        <SliderField v-model="item.opacity" label="Opacity" percent :min="0" :max="1" />
      </div>
      <div class="pair">
        <SliderField v-model="item.x" label="Horizontal" percent :min="0" :max="1" />
        <SliderField v-model="item.y" label="Vertical" percent :min="0" :max="1" />
      </div>
      <div class="pair">
        <SliderField v-model="item.rotation" label="Rotation" unit="°" :min="-180" :max="180" :step="1" />
        <SliderField v-model="item.corners" label="Round corners" unit="%" :min="0" :max="50" />
      </div>
      <ShadowFields v-model="item" />
    </template>
  </div>
</template>
