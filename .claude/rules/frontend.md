---
paths:
  - "frontend/**"
---

# Frontend

Vue 3, TypeScript, Tailwind CSS 4, Vite. There is no router and no store library; keep it that way unless there is a need.

## Vue

- Only `<script setup lang="ts">`, in the order script, template. Props and events are typed, `defineModel` is used for two-way values.
- Component files are `PascalCase.vue` with at least two words, composables `useSomething.ts`.
- The open project comes from `useOpenProject()`. Change it directly (`v-model="project.text.content"`), it is saved by itself. Call `flush()` before the server has to read the saved project.
- Workers and `structuredClone` refuse Vue's proxies. Hand over `plain(project)`, and keep answers of the server, songs and effects in `shallowRef`.
- After `model.value = x` in a component with `defineModel`, reading `model.value` still gives the old value until the parent has rendered. Use a local constant.
- Run requests with `useAction()`, which blocks buttons and keeps the error message. Show the message with `ProblemText`.
- Clean up timers, listeners, workers and animation frames in `onBeforeUnmount` or `onCleanup`.

## Look

- Use Tailwind classes in the template. No `<style>` blocks and no inline styles, except for values that are calculated.
- Colors, breakpoints (`tablet`, `wide`) and shared utilities (`stack`, `pair`, `actions`, `btn`, `btn-primary`, `note`) are in `src/style.css`. Use the names, never a hex color in a component.
- Plain elements are already styled there. Use the components in `app/fields/` for controls with a label.
- Every control has a label, state is announced with `role="status"` or `role="alert"`, and everything works with the keyboard.
- Texts are in simple English, address the user with "you" and say what to do next. Format numbers and dates with the locale `en`.

## TypeScript

- Prefer `const`, avoid `any` and type assertions. Interfaces that mirror a Python model name it in a comment.
- TypeScript stays at 6 until `vue-tsc` supports 7.
