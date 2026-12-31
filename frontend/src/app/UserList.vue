<script setup lang="ts">
import { onMounted, ref, shallowRef } from 'vue';
import { api } from '../api';
import { ProblemText, TextField } from './fields';
import { session, type User } from './session';
import { useAction } from './useAction';

const USERS_URL = '/api/users';

const users = shallowRef<User[]>([]);
/** Whose password is being changed, 'new' for a new user. */
const editing = ref('');
const name = ref('');
const password = ref('');
const done = ref('');
const { busy, problem, run } = useAction();
onMounted(() => run(async () => { users.value = await api.get(USERS_URL); }));

const edit = (id: string) => {
  editing.value = id;
  name.value = '';
  password.value = '';
  done.value = '';
  problem.value = '';
};
const add = () => run(async () => {
  users.value = await api.post<User[]>(USERS_URL, { name: name.value, password: password.value });
  const added = name.value.trim();
  edit('');
  done.value = `${added} can sign in now.`;
});
const changePassword = (user: User) => run(async () => {
  await api.put(`${USERS_URL}/${user.id}/password`, { password: password.value });
  edit('');
  done.value = `The password of ${user.name} is changed. Other browsers have to sign in again.`;
});
const remove = (user: User) => {
  if (!confirm(`Delete the user “${user.name}”? The projects stay.`)) return;
  edit('');
  run(async () => { users.value = await api.remove(`${USERS_URL}/${user.id}`); });
};
</script>

<template>
  <section class="stack">
    <h2>Users</h2>
    <p class="note">All users see the same projects and can change everything, including the settings and other users.</p>
    <ul class="grid gap-3">
      <li v-for="user in users" :key="user.id" class="stack gap-2.5 border-t border-line pt-3">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <span class="min-w-0 wrap-anywhere"><strong>{{ user.name }}</strong><template v-if="user.id === session?.user?.id"> (you)</template></span>
          <div class="actions">
            <button :disabled="busy" :aria-label="`Change password of ${user.name}`" @click="edit(user.id)">Change password</button>
            <button v-if="user.id !== session?.user?.id" :disabled="busy" :aria-label="`Delete ${user.name}`" @click="remove(user)">Delete</button>
          </div>
        </div>
        <form v-if="editing === user.id" class="stack" @submit.prevent="changePassword(user)">
          <TextField v-model="password" label="New password" type="password" required autocomplete="new-password" :minlength="8" :maxlength="200" hint="At least 8 characters." />
          <div class="actions">
            <button class="btn-primary" :disabled="busy">Save password</button>
            <button type="button" @click="edit('')">Cancel</button>
          </div>
        </form>
      </li>
    </ul>
    <form v-if="editing === 'new'" class="stack border-t border-line pt-3" @submit.prevent="add">
      <TextField v-model="name" label="Name" required autocomplete="off" autocapitalize="none" :maxlength="40" />
      <TextField v-model="password" label="Password" type="password" required autocomplete="new-password" :minlength="8" :maxlength="200" hint="At least 8 characters." />
      <div class="actions">
        <button class="btn-primary" :disabled="busy">Add user</button>
        <button type="button" @click="edit('')">Cancel</button>
      </div>
    </form>
    <div v-else class="actions"><button :disabled="busy" @click="edit('new')">Add a user</button></div>
    <p v-if="done" role="status">{{ done }}</p>
    <ProblemText :text="problem" />
  </section>
</template>
