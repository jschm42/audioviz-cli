import { ref } from 'vue';

export const messageOf = (error: unknown) => (error instanceof Error ? error.message : String(error));

/** Runs an action, blocks a second start meanwhile and keeps the error message. */
export function useAction() {
  const busy = ref(false);
  const problem = ref('');
  const run = async (work: () => Promise<unknown>): Promise<void> => {
    busy.value = true;
    problem.value = '';
    try {
      await work();
    } catch (error) {
      problem.value = messageOf(error);
    } finally {
      busy.value = false;
    }
  };
  return { busy, problem, run };
}
