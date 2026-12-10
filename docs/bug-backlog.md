# Bug backlog: inventory-management workshop app

Collected on 2026-12-10 from code reading, the Restocking build and a Playwright pass over every nav tab
(1100×750). The workshop says the app has planted bugs. Status after the first fixing round on `new_features`.

## Fixed (2026-12-10)

| # | Bug | Fix |
|---|---|---|
| 1 | `/api/tasks` missing → 404 on every page, task list never loads | Backend: in-memory tasks CRUD (`GET/POST /api/tasks`, `PATCH/DELETE /api/tasks/{id}`) |
| 2 | Dashboard "Create PO" did nothing: `<PurchaseOrderModal>` didn't exist | New `components/PurchaseOrderModal.vue` (create + view modes), registered in Dashboard |
| 3 | `/api/purchase-orders` missing | Backend: `POST /api/purchase-orders`, `GET /api/purchase-orders/{backlog_item_id}`; backlog items now carry `purchase_order_id` |
| 4 | `Backlog.vue` unreachable | Route `/backlog` added (no nav tab) |
| 5 | Dashboard `total_backlog_items` ignored filters | Now follows warehouse/category through the item SKU |
| 7 | "Top Products by Revenue" sorted by first-order date | Sorted by revenue, descending |
| 9 | ¥ on USD values without ×150 conversion | Fixed in Orders, Inventory, InventoryDetail/ProductDetail/CostDetail modals |
| 10 | Header overflowed at 1100px | Responsive header CSS (≤1400px) |
| 11 | Circuit Boards bar label clipped | Small bars show their label outside the bar |
| 12 | "1 days" | Singular key in en/ja |
| 13 | Debug `console.log` flood in `Reports.vue` | Removed; the error path uses `console.error` |
| 14 | Restocking stat cards wrapped 3 + 1 | 4-column grid (2 below 800px) |
| 15 | Restocking trends untranslated | Already used `t('trends.*')`; verified in ja |

Tests: 75 backend tests pass (14 new in `tests/backend/test_tasks_and_purchase_orders.py`).

## Not bugs (checked)

- **Revenue YTD $31.2M vs $9.6M goal**: the total matches the order line items exactly. The goal is a hard-coded
  $800K/month in `Dashboard.vue`; it's mock data, not a calculation error.
- **Drive Pulley / Compression Spring under "Sensors"**: that's how `inventory.json` and `orders.json` file them.

## Still open

| Where | Issue |
|---|---|
| `views/Spending.vue` | Same ¥-without-conversion bug (category amounts, transactions, bar tooltips); chart axis labels are hard-coded "25K/20K…", so it needs a chart rework |
| `views/Reports.vue` | Legacy code: Options API (project standard is Composition API), hard-coded `http://localhost:8001` instead of `api.js`, ignores the global filters, `var` loops, `$`-only tooltips |
| `App.vue` | Nav label "Reports" is hard-coded English |
| `views/Backlog.vue` | Text is hard-coded English |
| `useAuth.js:96`, `Spending.vue:451` | Placeholder `console.log`s (logout, transaction click) |
| Backend | Purchase orders, tasks and restock orders live in memory and reset on restart |

Restocking simplifications are in [restocking-assumptions.md](restocking-assumptions.md).
