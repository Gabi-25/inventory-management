# Vue 3 optimization checklist

Reference for the `vue-component-optimizer` skill. Each item: what to look for -> typical fix.

## Performance

### Template work
- [ ] Function calls in template that only depend on reactive state (`calculatePercentage(a, b)`, `getX(...)`) -> `computed`.
- [ ] Same expression repeated several times in a template (e.g. a ratio used for width, label and condition) -> one computed or a per-item precomputed field.
- [ ] Formatting/translation of every row computed at render time in large lists -> map once in a computed (`rows = items.map(i => ({ ...i, label: ... }))`).
- [ ] `Math`, `JSON`, `Date` exposed to the template to do calculations -> move logic to script.
- [ ] Inline `style="..."` objects created per row -> CSS classes.
- [ ] Same `@click` handler repeated on every `<td>` -> one handler on the `<tr>` with `@click.stop` on action cells.

### Lists and conditionals
- [ ] `v-for` without `:key`, or `:key="index"` on lists that reorder/insert -> stable id.
- [ ] `v-if` and `v-for` on the same element -> filter in a computed or wrap with `<template v-for>`.
- [ ] Frequently toggled elements (tabs, dropdowns, tooltips) using `v-if` -> `v-show`. Rarely shown heavy content (modals) -> keep `v-if` (and consider async component).
- [ ] Large lists with mostly static rows -> `v-memo="[item.id, item.updatedField]"`. Fully static blocks -> `v-once`.
- [ ] Very long lists (> ~500 rows) -> pagination or virtual scrolling.

### Reactivity
- [ ] Nested loops with `.find()`/`.filter()`/`.includes()` inside computeds -> precompute `Map`/`Set`.
- [ ] Several computeds iterating the same array separately -> one pass computed returning multiple aggregates (only if profiling/size justifies).
- [ ] Large API payloads only replaced, never mutated in place -> `shallowRef`.
- [ ] Static config/lookup tables (colors, month names, maps) defined inside computeds or `setup()` each time -> module-level constants; big objects in reactive state -> `markRaw`/`Object.freeze`.
- [ ] `watch(obj, ..., { deep: true })` or watching a whole store -> watch specific getters.
- [ ] Watchers that only derive state -> `computed`.
- [ ] Constants stored in `ref` (never reassigned) -> plain `const`.
- [ ] Unused computeds/refs returned from `setup()` -> remove (still evaluated if referenced, adds noise).
- [ ] Composable called inside a function or event handler (`useX()` not at top of `setup`) -> call once at top level.

### Loading and lifecycle
- [ ] All routes statically imported in the router -> `component: () => import('./views/X.vue')`.
- [ ] Heavy children rendered only on demand (modals, charts, editors) -> `defineAsyncComponent`.
- [ ] `addEventListener`, `setInterval`, `setTimeout`, `ResizeObserver`, sockets in `onMounted` without matching cleanup in `onUnmounted`/`onBeforeUnmount`.
- [ ] Concurrent reloads on rapid filter changes without cancellation -> `AbortController` or ignore stale responses (`onWatcherCleanup` / a request token).
- [ ] `error`/`loading` state not reset at the start of a reload.

## Reuse

- [ ] Same helper (translate*, format*, get*Badge) defined in multiple files -> move to `composables/` or `utils/`, import everywhere.
- [ ] Existing utils/composables not used (manual currency/date formatting, copying filter state instead of `useFilters`).
- [ ] Fetch boilerplate (`loading=true; try { await api... } catch { error=... } finally { loading=false }`) repeated -> `useAsyncData(fetcher, { watch: sources })`.
- [ ] Same "reload on filter change" `watch([...filters], load)` in many views -> a composable such as `useFilteredData(loadFn)`.
- [ ] Modal open/close + selected-item pairs (`showXModal`, `selectedX`, `openX()`) repeated -> `useModal()` returning `{ isOpen, payload, open, close }`.
- [ ] Repeated markup (KPI cards, stat tiles, badges, card headers, empty states, data tables) -> small presentational components with props/slots.
- [ ] Hardcoded colors/thresholds duplicated in script and CSS -> shared constants or CSS variables.
- [ ] Hardcoded UI strings bypassing i18n.
- [ ] Mixed Options API / `<script setup>` -> prefer `<script setup>` when touching a file (less boilerplate, no giant return object).
