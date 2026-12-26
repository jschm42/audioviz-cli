<script setup lang="ts">
import { computed, nextTick, ref, useTemplateRef } from 'vue';
import { api } from '../api';
import type { LyricLine } from '../project';
import AlignLyrics from './AlignLyrics.vue';
import { CheckField, FieldGroup, FieldRow, FileButton, ProblemText, SliderField } from './fields';
import TextStyleFields from './TextStyleFields.vue';
import { useAction } from './useAction';
import { useOpenProject } from './useProject';

const { lines, audio } = defineProps<{ lines: LyricLine[]; synced: boolean; duration: number; audio: HTMLAudioElement | null }>();
const emit = defineEmits<{ seek: [seconds: number] }>();

const STAMP = /^(?:\s*\[\d+:\d{2}(?:\.\d{1,3})?\]\s*)+/;
const HEADING = /^\s*\[[^\]]*\]\s*$/;
const PLACEHOLDER = 'Eine Zeile je Einblendung, mit oder ohne Zeit:\n[00:12.50] Erste Zeile';
/** How long before a line the song continues after taking its time back. */
const LEAD_SECONDS = 3;

const { lyrics } = useOpenProject().project;
const tapping = ref(false);
const aligning = ref(false);
const tapButton = useTemplateRef<HTMLButtonElement>('tapButton');
const { busy, problem, run } = useAction();

const rows = computed(() => lyrics.text.split('\n'));
const next = computed(() => rows.value.findIndex((row) => row.trim() && !STAMP.test(row) && !HEADING.test(row)));
const last = computed(() => rows.value.findLastIndex((row) => STAMP.test(row)));

function stamp(seconds: number): string {
  const hundredths = Math.round(Math.max(0, seconds) * 100);
  const two = (value: number) => String(value).padStart(2, '0');
  return `[${two(Math.floor(hundredths / 6000))}:${two(Math.floor(hundredths / 100) % 60)}.${two(hundredths % 100)}]`;
}
const setRow = (index: number, row: string) => { lyrics.text = rows.value.with(index, row).join('\n'); };

const importFile = ([file]: File[]) => run(async () => {
  const { text } = await api.post<{ text: string }>('/api/lyrics/import', { name: file.name, content: await file.text() });
  lyrics.text = text;
});
const begin = async () => {
  lyrics.text = rows.value.map((row) => row.replace(STAMP, '')).join('\n');
  tapping.value = true;
  emit('seek', 0);
  audio?.play().catch(() => undefined);
  await nextTick();
  tapButton.value?.focus(); // so that the space bar works at once
};
const tap = () => setRow(next.value, `${stamp((audio?.currentTime ?? 0) - lyrics.offset)} ${rows.value[next.value].trim()}`);
const takeBack = () => {
  const start = lines.at(-1)?.start ?? 0;
  setRow(last.value, rows.value[last.value].replace(STAMP, ''));
  emit('seek', Math.max(0, start + lyrics.offset - LEAD_SECONDS));
};
const finish = () => {
  tapping.value = false;
  audio?.pause();
};
const writeGuessed = () => { lyrics.text = lines.map((line) => `${stamp(line.start)} ${line.text}`).join('\n'); };
</script>

<template>
  <div class="stack">
    <CheckField v-model="lyrics.enabled" label="Lyrics einblenden" />
    <FieldRow v-slot="{ id }" label="Text">
      <textarea :id="id" v-model="lyrics.text" rows="10" maxlength="100000" :readonly="tapping || aligning" :placeholder="PLACEHOLDER" />
    </FieldRow>
    <FileButton label="Datei laden" accept=".lrc,.txt,.srt,.ass,.json" :disabled="busy || tapping || aligning" @files="importFile" />
    <ProblemText :text="problem" />
    <p v-if="lines.length && !tapping" class="note">{{ lines.length }} Zeilen{{ synced ? ' mit eigenen Zeiten.' : ', die Zeiten sind nur geschätzt.' }}</p>
    <div v-if="tapping" class="grid gap-3">
      <p>Drücke bei jedem Zeilenanfang auf den Knopf oder die Leertaste.</p>
      <p class="min-h-[2.7em] text-[1.3rem] leading-[1.35] text-accent">{{ next >= 0 ? rows[next].trim() : 'Alle Zeilen haben eine Zeit.' }}</p>
      <div class="actions">
        <button ref="tapButton" class="btn-primary" :disabled="next < 0" @click="tap">Zeile beginnt jetzt</button>
        <button :disabled="last < 0" @click="takeBack">Letzte zurücknehmen</button>
        <button @click="finish">Fertig</button>
      </div>
    </div>
    <div v-else class="actions">
      <button :disabled="!duration || !lines.length || aligning" @click="begin">Zeiten beim Hören setzen</button>
      <button v-if="!synced && lines.length && !aligning" @click="writeGuessed">Geschätzte Zeiten in den Text schreiben</button>
    </div>
    <AlignLyrics v-if="!tapping" v-model:text="lyrics.text" v-model:running="aligning" :disabled="!duration" />
    <SliderField v-model="lyrics.offset" label="Alle Zeiten verschieben" unit="s" :min="-5" :max="5" :step="0.05" hint="Negative Werte zeigen den Text früher." />
    <SliderField v-model="lyrics.fade" label="Ein- und Ausblenden" unit="s" :min="0" :max="3" :step="0.05" />
    <FieldGroup title="Aussehen" open><TextStyleFields v-model="lyrics.style" /></FieldGroup>
  </div>
</template>
