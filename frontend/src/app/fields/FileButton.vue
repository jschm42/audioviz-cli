<script setup lang="ts">
defineProps<{ label: string; accept: string; multiple?: boolean; disabled?: boolean }>();
const emit = defineEmits<{ files: [files: File[]] }>();

const choose = (event: Event) => {
  const input = event.target as HTMLInputElement;
  const files = [...(input.files ?? [])];
  input.value = ''; // the same file can be chosen again
  if (files.length) emit('files', files);
};
</script>

<template>
  <label class="btn relative focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-accent" :class="{ 'cursor-default opacity-50': disabled }">
    {{ label }}
    <input class="absolute inset-0 w-full cursor-pointer opacity-0" type="file" :accept="accept" :multiple="multiple" :disabled="disabled" @change="choose" />
  </label>
</template>
