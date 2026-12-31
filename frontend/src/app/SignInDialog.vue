<script setup lang="ts">
import { computed, onMounted, ref, useTemplateRef } from 'vue';
import { ProblemText, TextField } from './fields';
import { loadSession, session, setUp, signIn } from './session';
import { useAction } from './useAction';

/** Covers the page until somebody has signed in. What is open behind it stays as it is. */
const dialog = useTemplateRef<HTMLDialogElement>('dialog');
const isSetup = computed(() => session.value?.setup ?? false);
const code = ref('');
const name = ref('');
const password = ref('');
const { busy, problem, run } = useAction();
const show = () => dialog.value?.showModal();
onMounted(show);

const submit = () => run(async () => {
  if (!isSetup.value) return signIn(name.value, password.value);
  try {
    await setUp(code.value, name.value, password.value);
  } catch (error) {
    // Somebody may have created the first account meanwhile.
    await loadSession();
    throw error;
  }
});
</script>

<template>
  <!-- Browsers close a dialog on the second Escape, whatever the page says. -->
  <dialog ref="dialog" class="m-auto max-h-[95vh] w-[min(400px,calc(100vw-2rem))] overflow-y-auto rounded-sm border border-line bg-panel p-6 text-text backdrop:bg-ground"
    aria-labelledby="sign-in-title" @cancel.prevent @close="show">
    <form class="stack" @submit.prevent="submit">
      <div class="flex items-center gap-2.5 text-[1.1rem] font-bold"><img class="size-8" src="/logo.svg" alt="" />ClipWeaver</div>
      <h1 id="sign-in-title" class="text-[1.4rem]">{{ isSetup ? 'Create your account' : 'Sign in' }}</h1>
      <template v-if="isSetup">
        <p>This is the first account of the studio. You can add more users later on the Admin page.</p>
        <TextField v-model="code" label="Setup code" required autocomplete="off" autocapitalize="characters" :maxlength="40"
          hint="The studio shows it in the terminal when it starts. It is also in the file studio-setup-code in the data folder." />
      </template>
      <TextField v-model="name" label="Name" required autocomplete="username" autocapitalize="none" :maxlength="40" />
      <TextField v-model="password" label="Password" type="password" required :autocomplete="isSetup ? 'new-password' : 'current-password'"
        :minlength="isSetup ? 8 : undefined" :maxlength="200" :hint="isSetup ? 'At least 8 characters.' : undefined" />
      <ProblemText :text="problem" />
      <button class="btn-primary" :disabled="busy">{{ isSetup ? 'Create account' : 'Sign in' }}</button>
    </form>
  </dialog>
</template>
