<script setup lang="ts">
import { ProblemText } from './fields';
import { session, signOut } from './session';
import { useAction } from './useAction';

const { busy, problem, run } = useAction();
</script>

<template>
  <div v-if="session?.user" class="ml-auto flex min-w-0 items-center gap-3">
    <span class="max-w-[160px] truncate text-quiet" :title="session.user.name">{{ session.user.name }}</span>
    <button :disabled="busy" @click="run(signOut)">Sign out</button>
    <ProblemText :text="problem" />
  </div>
</template>
