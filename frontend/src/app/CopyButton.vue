<script setup lang="ts">
import { onBeforeUnmount, ref } from 'vue';
import { ProblemText } from './fields';
import { useAction } from './useAction';

const { text } = defineProps<{ label: string; text: string; disabled?: boolean }>();

const SHOWN_MS = 2000;
const copied = ref(false);
let timer: ReturnType<typeof setTimeout> | undefined;
onBeforeUnmount(() => clearTimeout(timer));

const { problem, run } = useAction();
const copy = () => run(async () => {
  await navigator.clipboard.writeText(text);
  copied.value = true;
  clearTimeout(timer);
  timer = setTimeout(() => { copied.value = false; }, SHOWN_MS);
});
</script>

<template>
  <div class="actions">
    <button :disabled="disabled || !text.trim()" @click="copy">{{ label }}</button>
    <span class="note" role="status">{{ copied ? 'Copied' : '' }}</span>
    <ProblemText :text="problem" />
  </div>
</template>
