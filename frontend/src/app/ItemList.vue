<script setup lang="ts">
/** Names of the texts or images of a project, in order, with their start times in a sequence. */
defineProps<{ label: string; names: string[]; starts: number[] | null }>();
const selected = defineModel<number>({ required: true });
const emit = defineEmits<{ move: [index: number, by: -1 | 1]; remove: [index: number] }>();
defineSlots<{ picture?: (props: { index: number }) => unknown }>();

const clock = (seconds: number) => `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, '0')}`;
</script>

<template>
  <ol v-if="names.length" class="grid grid-cols-1 gap-2" :aria-label="label">
    <li v-for="(name, i) in names" :key="i" class="flex items-center gap-1.5">
      <button class="flex min-w-0 flex-1 items-center gap-2 text-left aria-pressed:border-accent" :aria-pressed="i === selected" @click="selected = i">
        <span v-if="starts" class="text-quiet tabular-nums">{{ clock(starts[i]) }}</span>
        <slot name="picture" :index="i" />
        <span class="truncate" :title="name">{{ name }}</span>
      </button>
      <button :disabled="i === 0" :aria-label="`Move ${name} up`" title="Move up" @click="emit('move', i, -1)">↑</button>
      <button :disabled="i === names.length - 1" :aria-label="`Move ${name} down`" title="Move down" @click="emit('move', i, 1)">↓</button>
      <button :aria-label="`Remove ${name}`" title="Remove" @click="emit('remove', i)">✕</button>
    </li>
  </ol>
</template>
