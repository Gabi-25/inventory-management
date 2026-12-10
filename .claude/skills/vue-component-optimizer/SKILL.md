---
name: vue-component-optimizer
description: Analyze Vue 3 component structure and suggest optimizations for rendering performance and code reuse. Use this skill when asked to analyze, review, audit, or optimize .vue files, views, components or composables, find duplicated markup/logic across components, or investigate slow re-renders in the client/ frontend. Do not use it for writing new features, styling-only changes, backend/FastAPI code, or running tests; it produces a report and does not edit code unless the user asks.
---

# Vue Component Optimizer

Review Vue 3 single-file components and report prioritized, evidence-backed optimizations for **performance** and **reuse**. Default output is a report. **Do not edit code unless the user explicitly asks** for the fixes.

The detailed list of checks lives in [checklist.md](checklist.md). Read it before step 3.

## Project context (inventory-management)

- Client: Vue 3 + Vite in `client/`. Router is set up in `client/src/main.js`.
- Views: `client/src/views/*.vue` (several are large; `Dashboard.vue` is ~1300 lines).
- Components: `client/src/components/*.vue` (mostly modals, `FilterBar`, `ProfileMenu`).
- Composables: `client/src/composables/` - `useFilters` (singleton filter state + `getCurrentFilters()`), `useI18n` (`t`, `currentCurrency`, `translateProductName`, `translateWarehouse`, ...), `useAuth`.
- Utils: `client/src/utils/currency.js` (`formatCurrency`, `formatCurrencyWithDecimals`). API client: `client/src/api.js`.
- Mixed API styles: views use Options API with a `setup()` function returning a large object; newer components use `<script setup>`.

In other Vue 3 projects, discover the equivalents (router file, `views/` or `pages/`, `components/`, `composables/`, `utils/`) in step 1 instead of assuming these paths.

## Workflow

### 1. Locate targets

- If the user named files, analyze only those (plus whatever they import).
- Otherwise list candidates and sort by size: `wc -l client/src/views/*.vue client/src/components/*.vue | sort -n`.
- Always inventory shared code first so you can tell when it is ignored:
  `ls client/src/composables client/src/utils` and grep their exports (`grep -n "export" client/src/composables/*.js client/src/utils/*.js`).
- Find the router file and check how routes import views (static vs `() => import(...)`).

### 2. Analyze structure

For each target, record:
- Line counts of `<template>`, `<script>`, `<style>` (`grep -n "<template>\|</template>\|<script\|</script>\|<style" File.vue`). Flag files over ~400 lines or templates over ~200 lines as split candidates.
- API style: `<script setup>` vs Options API / `setup()` return object. Note size of the returned object (large returns hide unused bindings).
- Props/emits: declared with types/validators? `defineProps`/`defineEmits` or `props:`/`emits:`. Undeclared emits, prop mutation.
- Child components used, and which are heavy but conditionally shown (modals, charts) - candidates for `defineAsyncComponent`.
- Data flow: which refs come from API calls, which computeds derive from them, what watchers trigger reloads.

### 3. Performance checks

Run each check in [checklist.md](checklist.md#performance). Key ones:
- Methods called in the template that should be `computed` (recalculated every render).
- Expensive inline expressions in templates (repeated math, `.find()`, `.filter()`, formatting in loops).
- `v-for` without a stable `:key` (or index as key on mutable lists); `v-if` together with `v-for` on one element.
- `v-if` vs `v-show` for frequently toggled UI.
- O(n*m) work inside computeds (e.g. `array.find()` inside a loop) -> build a `Map`/`Set` once.
- Deep watchers / watching whole objects; watchers that could be computeds.
- Large static or API-only-read data in `ref`/`reactive` -> `shallowRef` / `markRaw` / `Object.freeze`.
- Static subtrees -> `v-once`; long lists with rare item changes -> `v-memo`.
- Static route imports -> lazy routes; heavy conditional children -> `defineAsyncComponent`.
- Listeners, intervals, observers added in `onMounted` without cleanup in `onUnmounted`.
- Composables called inside functions/handlers instead of at the top of `setup()`.

### 4. Reuse checks

Run each check in [checklist.md](checklist.md#reuse). Key ones:
- Duplicated helpers across files: `grep -n "const translateCategory\|const formatDate\|const translatePriority\|const getStockBadge" client/src -r`.
- Repeated fetch/loading/error boilerplate (`loading.value = true` ... `try/catch/finally`) -> a `useAsyncData`-style composable.
- Repeated "reload when filters change" watchers over `useFilters()` refs -> a single composable helper.
- Repeated markup blocks (cards, KPI tiles, badges, tables, modal open/close state) -> small presentational components.
- Formatting done by hand when a util exists (e.g. `` `$${(v/1000).toFixed(1)}K` `` instead of `utils/currency.js`).
- Hardcoded user-facing strings that bypass `t()`.

For every duplication finding, cite **all** occurrences (file:line), not only the target file.

### 5. Report

Output exactly this structure:

```markdown
## Vue component review: <scope>

**Summary:** <1-2 sentences: biggest wins, overall health>

| # | Severity | Location | Issue | Suggested fix |
|---|----------|----------|-------|---------------|
| 1 | High | views/Dashboard.vue:508 | `inventoryItems.find()` inside nested order loop (O(orders*items*inventory)) | Build `Map` by SKU once in a computed |
| ... |

### Refactor plan
1. <Quick wins: low risk, local changes>
2. <Extractions: composables/components shared across files>
3. <Structural: split large views, lazy routes, migrate to script setup>

### Not flagged / assumptions
- <checks that passed or could not be verified>
```

Severity guide:
- **High**: visible correctness or perf impact (bug, O(n^2+) on real data, leak, every-render heavy work).
- **Medium**: measurable but small perf cost, or duplication in 3+ files.
- **Low**: style/maintainability, micro-optimizations, duplication in 2 files.

Rules:
- Every finding needs a `file:line` and must be verified by reading the code; no speculative findings.
- Prefer at most ~15 findings, ordered by severity then impact. Merge repeats into one row with multiple locations.
- Suggest fixes that reuse existing composables/utils before proposing new ones.
- Bugs found along the way (e.g. wrong constants, state not reset) belong in the table too, marked High.
- Stop after the report. Offer to apply specific fixes; only edit code when the user asks.
