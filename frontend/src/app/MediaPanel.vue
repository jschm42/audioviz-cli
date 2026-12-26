<script setup lang="ts">
import { computed, ref } from 'vue';
import BackgroundFields from './BackgroundFields.vue';
import { NumberField, SelectField } from './fields';
import MediaField from './MediaField.vue';
import { useOpenProject } from './useProject';

defineProps<{ songState: string }>();
const { project } = useOpenProject();

const FORMATS = [
  ['1920x1080', 'Querformat 1920 × 1080'],
  ['1280x720', 'Querformat 1280 × 720'],
  ['2560x1440', 'Querformat 2560 × 1440'],
  ['3840x2160', 'Querformat 3840 × 2160 (4K)'],
  ['1080x1920', 'Hochformat 1080 × 1920'],
  ['1080x1350', 'Hochformat 1080 × 1350'],
  ['1080x1080', 'Quadrat 1080 × 1080'],
  ['', 'Eigene Größe'],
] as const;
type Format = (typeof FORMATS)[number][0];
const RATES = [24, 25, 30, 50, 60].map((fps) => [fps, String(fps)] as const);

const known = () => FORMATS.find(([key]) => key === `${project.canvas.width}x${project.canvas.height}`)?.[0];
const custom = ref(!known());
const format = computed<Format>({
  get: () => (custom.value ? '' : known() ?? ''),
  set: (value) => {
    custom.value = value === '';
    const [width, height] = value.split('x').map(Number);
    if (value) Object.assign(project.canvas, { width, height });
  },
});
</script>

<template>
  <div class="stack">
    <MediaField v-model="project.audio" kind="audio" label="Song" empty="Noch kein Song" />
    <p v-if="songState" class="note" role="status">{{ songState }}</p>
    <BackgroundFields />
    <SelectField v-model="format" label="Format" :options="FORMATS" />
    <div v-if="custom" class="pair">
      <NumberField v-model="project.canvas.width" label="Breite" :min="128" :max="3840" :step="2" />
      <NumberField v-model="project.canvas.height" label="Höhe" :min="128" :max="3840" :step="2" />
    </div>
    <SelectField v-model="project.canvas.fps" label="Bilder pro Sekunde" :options="RATES" />
  </div>
</template>
