import { computed, ref } from 'vue';
import { startsOf } from '../layers';
import type { Layer } from '../project';

/** The list of a layer: which item is chosen, and how to change the order. */
export function useItems<T extends { seconds: number }>(layer: Layer<T>) {
  const selected = ref(0);
  const item = computed(() => layer.items.at(selected.value));
  const starts = computed(() => startsOf(layer.items));

  const add = (added: T) => {
    layer.items.push(added);
    selected.value = layer.items.length - 1;
  };
  const remove = (index: number) => {
    layer.items.splice(index, 1);
    if (index < selected.value || selected.value === layer.items.length) selected.value = Math.max(0, selected.value - 1);
  };
  const move = (index: number, by: -1 | 1) => {
    const [moved] = layer.items.splice(index, 1);
    layer.items.splice(index + by, 0, moved);
    if (selected.value === index) selected.value = index + by;
    else if (selected.value === index + by) selected.value = index;
  };
  return { selected, item, starts, add, remove, move };
}
