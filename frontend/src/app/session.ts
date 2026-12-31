import { shallowRef } from 'vue';
import { api, onSignedOut } from '../api';

/** Mirrors the users in clipweaver/studio/access.py. */
export interface User {
  id: string;
  name: string;
}

/** Mirrors the session in clipweaver/studio/access.py. */
export interface Session {
  /** False if only this computer can reach the studio. */
  required: boolean;
  /** True until the first user exists. */
  setup: boolean;
  user: User | null;
}

const SESSION_URL = '/api/session';

/** Shared by the whole interface, null until the server has answered. */
export const session = shallowRef<Session | null>(null);

export const loadSession = async () => { session.value = await api.get<Session>(SESSION_URL); };

const enter = (user: User) => { session.value = { required: true, setup: false, user }; };
export const signIn = async (name: string, password: string) => enter(await api.post(SESSION_URL, { name, password }));
export const setUp = async (code: string, name: string, password: string) =>
  enter(await api.post(`${SESSION_URL}/setup`, { code, name, password }));

/** Loads the page again, so that nothing of the user stays in it. */
export const signOut = async () => {
  await api.remove(SESSION_URL);
  location.replace('/');
};

onSignedOut(() => {
  if (session.value?.user) session.value = { ...session.value, user: null };
});
